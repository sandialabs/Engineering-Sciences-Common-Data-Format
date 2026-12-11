import sys
import warnings
sys.path.insert(0,'..')
import escdf
import pytest
import os
import h5py
THIS_DIR = os.path.dirname(os.path.abspath(__file__))

import numpy as np
rng = np.random.default_rng()
FLOAT_SCALE = 10000
MAX_RAGGED_LENGTH = 50

@pytest.mark.parametrize('data_type',[
    'u1','u2','u4','u8',
    'i1','i2','i4','i8',
    'f4','f8',
    'c8','c16', 
    ])
@pytest.mark.parametrize('data_shape',[
    [],
    [8],
    [9,6],
    [12,8,10]
    ])
@pytest.mark.parametrize('stride',[
    1,
    2
    ])
def test_valid_storage_and_recall(data_type,data_shape,stride):
    print('data_type = {:}; data_shape = {:}; stride = {:};'.format(repr(data_type),data_shape,stride))
    strides = tuple([slice(0,size,stride) for size in data_shape])
    stride_sizes = [len(np.arange(sz)[sd]) for sz,sd in zip(data_shape,strides)]
    
    ragged_array = escdf.escdf_property.RaggedArray(
        data_shape,data_type)
    
    for key,value in np.ndenumerate(ragged_array):
        assert value.dtype == data_type
        assert value.size == 0
        assert value.ndim == 1
    
    if 'u' in data_type or 'i' in data_type:
        data = np.ndarray(stride_sizes,dtype='object')
        for key in np.ndindex(*stride_sizes):
            data[key] = rng.integers(2**64-1,dtype='u8',size=np.random.randint(MAX_RAGGED_LENGTH)).astype(data_type)
    elif 'f' in data_type:
        data = np.ndarray(stride_sizes,dtype='object')
        for key in np.ndindex(*stride_sizes):
            data[key] = (FLOAT_SCALE*rng.random(dtype='f8',size=np.random.randint(MAX_RAGGED_LENGTH))-FLOAT_SCALE/2).astype(data_type)
    elif 'c' in data_type:
        data = np.ndarray(stride_sizes,dtype='object')
        for key in np.ndindex(*stride_sizes):
            size = np.random.randint(MAX_RAGGED_LENGTH)
            data[key] = (FLOAT_SCALE*rng.random(dtype='f8',size=size)-FLOAT_SCALE/2+
                         1j*(FLOAT_SCALE*rng.random(dtype='f8',size=size)-FLOAT_SCALE/2)).astype(data_type)
            
    ragged_array[strides] = data
    received_data = ragged_array[strides]
    for key in np.ndindex(*data.shape):
        np.testing.assert_array_equal(received_data[key],data[key])
    

def _entries(ragged_array):
    return [(entry.shape, entry.tolist()) for entry in ragged_array.flat]


def test_scalar_entry_is_stored_as_length_one_entry():
    whole = escdf.escdf_property.RaggedArray((2,), 'u8')
    whole[...] = [[1, 2], 5]
    assert _entries(whole) == [((2,), [1, 2]), ((1,), [5])]

    single = escdf.escdf_property.RaggedArray((2,), 'u8')
    single[0] = 5
    assert _entries(single) == [((1,), [5]), ((0,), [])]


@pytest.mark.parametrize('index, value', [
    (Ellipsis, [[[1, 2], [3, 4]], [5]]),
    (0, [[1, 2], [3, 4]]),
    (Ellipsis, [[[1, 2], [3]], [5]]),
    ])
def test_multidimensional_entry_is_rejected(index, value):
    # Entries are one-dimensional; they must not be silently flattened.
    ragged = escdf.escdf_property.RaggedArray((2,), 'u8')
    with pytest.raises(ValueError, match='one-dimensional'):
        ragged[index] = value


@pytest.mark.parametrize('index, value, expected', [
    (Ellipsis, [[1.0, np.nan], [2.0]], [[1.0, np.nan], [2.0]]),
    (0, [np.nan, 1.0], [[np.nan, 1.0], []]),
    ])
def test_nan_entries_are_accepted(index, value, expected):
    ragged = escdf.escdf_property.RaggedArray((2,), 'f8')
    ragged[index] = value
    for entry, expected_entry in zip(ragged.flat, expected):
        np.testing.assert_array_equal(entry, expected_entry)


def test_complex_nan_entry_does_not_hide_precision_loss():
    ragged = escdf.escdf_property.RaggedArray((1,), 'c8')
    with pytest.warns(escdf.LossyConversionWarning):
        ragged[...] = [[complex(0.1, np.nan)]]


def test_dataset_rejects_multidimensional_ragged_entry():
    dataset = escdf.Dataset('g', 'geometry', 'Ragged entry test')
    with pytest.raises(ValueError):
        dataset.line_connection = [[[1, 2], [3, 4]], [5]]


@pytest.mark.parametrize('shape, index, value, expected', [
    ((3,), Ellipsis, [1, 2, 3], [[1], [2], [3]]),
    ((3,), Ellipsis, [[1, 2], [3], [4, 5, 6]], [[1, 2], [3], [4, 5, 6]]),
    ((2,), Ellipsis, [[1, 2], [3, 4]], [[1, 2], [3, 4]]),
    ((2, 2), Ellipsis, [[1, 2], [3, 4]], [[1], [2], [3], [4]]),
    ((2, 2), Ellipsis, np.arange(8).reshape(2, 2, 2), [[0, 1], [2, 3], [4, 5], [6, 7]]),
    ((4,), slice(1, 3), [7, 8], [[], [7], [8], []]),
    ((4,), slice(1, 3), [[1, 2], [3]], [[], [1, 2], [3], []]),
    ])
def test_whole_array_assignment_supplies_one_entry_per_element(shape, index, value, expected):
    ragged = escdf.escdf_property.RaggedArray(shape, 'u8')
    ragged[index] = value
    assert [entry.tolist() for entry in ragged.flat] == expected


@pytest.mark.parametrize('shape, index, value', [
    ((3,), Ellipsis, [1, 2]),
    ((2,), Ellipsis, [[1, 2, 3]]),
    ((2, 2), Ellipsis, [[1, 2], [3]]),
    ((3,), Ellipsis, 5),
    ((4,), slice(1, 3), [7, 8, 9]),
    ])
def test_whole_array_assignment_does_not_broadcast_entries(shape, index, value):
    # An entry must never be silently copied into several elements.
    ragged = escdf.escdf_property.RaggedArray(shape, 'u8')
    with pytest.raises(ValueError, match='one entry per'):
        ragged[index] = value


def test_dataset_and_index_assignment_interpret_ragged_input_consistently():
    dataset = escdf.Dataset('g', 'geometry', 'Ragged consistency test')
    dataset.line_connection = [1, 2]
    from_dataset = [entry.tolist() for entry in dataset.line_connection[...].flat]

    dataset.line_connection[...] = [3, 4]
    from_index = [entry.tolist() for entry in dataset.line_connection[...].flat]

    assert from_dataset == [[1], [2]]
    assert from_index == [[3], [4]]


@pytest.mark.parametrize('datatype, index, value', [
    ('u1', Ellipsis, [[1.0, 255.0], [np.int64(0)]]),
    ('i8', 0, np.array([-1, 2**62])),
    ('f4', Ellipsis, [[1.5, np.nan], [-np.inf]]),
    ('c8', 1, [1.5 - 2.25j]),
    ])
def test_exact_ragged_entries_emit_no_lossy_conversion_warning(datatype, index, value):
    ragged = escdf.escdf_property.RaggedArray((2,), datatype, name='p')
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        ragged[index] = value


@pytest.mark.parametrize('datatype, index, value, expected', [
    ('u1', Ellipsis, [[1.5, 2], [2.7]], [[1, 2], [2]]),
    ('u1', 0, [0.5, 3], [[0, 3], []]),
    ('f4', Ellipsis, [[0.1], [1.0]], [[np.float32(0.1)], [1.0]]),
    ('f8', 1, [1.0 + 2.0j], [[], [1.0]]),
    ])
def test_lossy_ragged_entries_warn_once_and_store_converted_values(
        datatype, index, value, expected):
    ragged = escdf.escdf_property.RaggedArray((2,), datatype, name='p')
    with pytest.warns(escdf.LossyConversionWarning, match='property p') as record:
        ragged[index] = value
    assert len(record) == 1
    for entry, expected_entry in zip(ragged.flat, expected):
        assert entry.dtype == datatype
        np.testing.assert_array_equal(entry, expected_entry)


@pytest.mark.parametrize('datatype, index, value, message', [
    ('u1', Ellipsis, [[1, 2], np.array([300])], 'from 0 to 255'),
    ('u8', 0, np.array([-1, 2]), 'from 0 to'),
    ('u1', Ellipsis, [[1.0], [np.nan]], 'NaN or infinite'),
    ('f4', 1, [1e300], 'magnitudes up to'),
    ])
def test_out_of_range_ragged_entries_raise_and_store_nothing(
        datatype, index, value, message):
    ragged = escdf.escdf_property.RaggedArray((2,), datatype, name='p')
    ragged[...] = [[7], [8]]
    with pytest.raises(ValueError, match=message):
        ragged[index] = value
    assert [entry.tolist() for entry in ragged.flat] == [[7], [8]]


@pytest.fixture
def ragged_integer_or_real_specification(tmp_path):
    spec_dir = tmp_path / 'ragged_specs'
    spec_dir.mkdir()
    (spec_dir / 'ragged_integer_or_real_spec.txt').write_text(
        'ragged_integer_or_real_spec - v0.1.0\n'
        '------------------------------------\n'
        'extends: activity_result\n'
        '\n'
        'properties\n'
        '----------\n'
        'counts - u1 - num_values - variable_length,or:counts:small_integers\n'
        'counts - f8 - num_values - variable_length,or:counts:real_numbers\n'
        'only_counts - u1 - num_values - variable_length\n',
        encoding='utf-8',
    )
    escdf.reload_specification_cache()
    escdf.load_specification_directory(str(spec_dir))
    yield
    escdf.reload_specification_cache()


@pytest.mark.parametrize('value, expected_datatype', [
    ([[1.5, 2.0], [3.0]], 'f8'),
    ([[1.0, 2.0], [3.0]], 'u1'),
    ([[1, 2], np.array([-1])], 'f8'),
    ])
def test_ragged_candidate_selection_rejects_lossy_definitions_without_warning(
        ragged_integer_or_real_specification, value, expected_datatype):
    dataset = escdf.Dataset('ds', 'ragged_integer_or_real_spec', 'Ragged lossy test')
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        dataset.counts = value
    assert dataset.counts.datatype == expected_datatype


def test_lossy_assignment_to_single_definition_ragged_property_warns(
        ragged_integer_or_real_specification):
    dataset = escdf.Dataset('ds', 'ragged_integer_or_real_spec', 'Ragged lossy test')
    with pytest.warns(escdf.LossyConversionWarning,
                      match='property only_counts .*1.5 was stored as 1') as record:
        dataset.only_counts = [[1.5, 2.0], [3.7]]
    assert len(record) == 1
    assert [entry.tolist() for entry in dataset.only_counts[...].flat] == [[1, 2], [3]]


def test_out_of_range_assignment_to_single_definition_ragged_property_raises(
        ragged_integer_or_real_specification):
    dataset = escdf.Dataset('ds', 'ragged_integer_or_real_spec', 'Ragged lossy test')
    with pytest.raises(ValueError, match='Could not build') as error:
        dataset.only_counts = [[1, 2], [300]]
    assert 'from 0 to 255' in str(error.value.__cause__)
