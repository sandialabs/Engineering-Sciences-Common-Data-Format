import sys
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
    with pytest.raises(ValueError):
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
