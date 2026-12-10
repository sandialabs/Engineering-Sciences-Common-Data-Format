import sys

sys.path.insert(0, "..")
import os
import string
import warnings

import h5py
import numpy as np
import pytest

import escdf
from escdf.backing import HDF5Location

rng = np.random.default_rng()
FLOAT_SCALE = 10000
CHARACTERS = string.ascii_letters + string.digits
MAX_RAGGED_LENGTH = 50
THIS_DIR = os.path.dirname(os.path.abspath(__file__))


def make_hdf5_property_with_logical_context(
    escdf,
    h5_file,
    parent_name,
    property_name,
    datatype,
    shape,
    *,
    ragged=False,
    in_memory=True,
):
    """
    Create an HDF5-backed property inside a minimal logical ESCDF context.

    This is intended for low-level property tests that need assignment to
    write through to HDF5 under the target-aware logical/backing model.
    """
    parent_group = h5_file.create_group(parent_name)

    root = escdf.ESCDF()
    root._hdf5_location = HDF5Location.from_h5_object(h5_file)

    dataset = escdf.Dataset(parent_name, "scalar", "Property test logical parent")
    root._insert_metadata_native(dataset)

    prop = escdf.Property(
        property_name,
        datatype,
        shape,
        hdf5group=None if in_memory else parent_group,
        ragged=ragged,
    )
    prop.set_logical_parent(dataset)

    return prop, dataset, root


@pytest.fixture
def hdf5_file_path(tmp_path):
    file_path = tmp_path / "escdf_property_test.h5"
    file = h5py.File(file_path, "w", libver="latest")
    file.close()
    yield file_path


@pytest.mark.parametrize(
    "data_type",
    [
        "u1",
        "u2",
        "u4",
        "u8",
        "i1",
        "i2",
        "i4",
        "i8",
        "f4",
        "f8",
        "c8",
        "c16",
        "str",
        "bytes",
    ],
)
@pytest.mark.parametrize("data_shape", [[], [8], [9, 6], [12, 8, 10]])
@pytest.mark.parametrize("stride", [1, 2])
@pytest.mark.parametrize("in_memory", [True, False])
@pytest.mark.parametrize("ragged", [True, False])
def test_storage_and_recall(
    hdf5_file_path, data_type, data_shape, stride, in_memory, ragged
):
    # Open the HDF5 file
    hdf5_file = h5py.File(hdf5_file_path, "r+")

    ndim = len(data_shape)
    name = "{:}_{:}_ndim_{:}_stride_{:}".format(
        data_type, "in_memory" if in_memory else "on_disk", ndim, stride
    )
    try:
        prop, parent, root = make_hdf5_property_with_logical_context(
            escdf,
            hdf5_file,
            f"{name}_parent",
            name,
            data_type,
            data_shape,
            ragged=ragged,
            in_memory=in_memory,
        )
    except ValueError as e:
        assert str(
            e
        ) == 'Properties with "{:}" datatypes do not support ragged arrays.'.format(
            data_type
        )
        return
    assert prop.name == name
    assert prop.datatype == data_type
    assert prop.shape == tuple(data_shape)

    strides = tuple([slice(0, size, stride) for size in data_shape])
    stride_sizes = [len(np.arange(sz)[sd]) for sz, sd in zip(data_shape, strides)]

    if "u" in data_type or "i" in data_type:
        if ragged:
            data = np.ndarray(stride_sizes, dtype="object")
            for key in np.ndindex(*stride_sizes):
                data[key] = rng.integers(
                    2**64 - 1, dtype="u8", size=np.random.randint(MAX_RAGGED_LENGTH)
                ).astype(data_type)
        else:
            data = rng.integers(2**64 - 1, dtype="u8", size=stride_sizes).astype(
                data_type
            )
    elif "f" in data_type:
        if ragged:
            data = np.ndarray(stride_sizes, dtype="object")
            for key in np.ndindex(*stride_sizes):
                data[key] = (
                    FLOAT_SCALE
                    * rng.random(dtype="f8", size=np.random.randint(MAX_RAGGED_LENGTH))
                    - FLOAT_SCALE / 2
                ).astype(data_type)
        else:
            data = (
                FLOAT_SCALE * rng.random(dtype="f8", size=stride_sizes)
                - FLOAT_SCALE / 2
            ).astype(data_type)
    elif "c" in data_type:
        if ragged:
            data = np.ndarray(stride_sizes, dtype="object")
            for key in np.ndindex(*stride_sizes):
                size = np.random.randint(MAX_RAGGED_LENGTH)
                data[key] = (
                    FLOAT_SCALE * rng.random(dtype="f8", size=size)
                    - FLOAT_SCALE / 2
                    + 1j
                    * (
                        FLOAT_SCALE * rng.random(dtype="f8", size=size)
                        - FLOAT_SCALE / 2
                    )
                ).astype(data_type)
        else:
            data = (
                FLOAT_SCALE
                * rng.random(dtype="f8", size=stride_sizes).astype(data_type)
                - FLOAT_SCALE / 2
                + 1j
                * (
                    FLOAT_SCALE
                    * rng.random(dtype="f8", size=stride_sizes).astype(data_type)
                    - FLOAT_SCALE / 2
                )
            ).astype(data_type)
    elif data_type == "str":
        data = np.ndarray(stride_sizes, dtype="object")
        for key in np.ndindex(*stride_sizes):
            data[key] = "".join(
                [
                    CHARACTERS[i]
                    for i in rng.integers(
                        len(CHARACTERS), size=np.random.randint(MAX_RAGGED_LENGTH)
                    )
                ]
            )
    elif data_type == "bytes":
        data = np.ndarray(stride_sizes, dtype="object")
        for key in np.ndindex(*stride_sizes):
            data[key] = rng.integers(
                2**64 - 1, dtype="u8", size=np.random.randint(MAX_RAGGED_LENGTH)
            ).astype("u1")

    if len(data_shape) == 0:
        prop[...] = data
        if data.dtype == "object":
            actual = prop[...]
            was_called = False
            for key in np.ndindex(*data.shape):
                was_called = True
                if prop.datatype == "str":
                    np.testing.assert_array_equal(actual, data[key])
                else:
                    np.testing.assert_array_equal(actual[key], data[key])
            assert was_called
        else:
            np.testing.assert_array_equal(prop[...], data)
    else:
        prop[strides] = data
        if data.dtype == "object":
            actual = prop[strides]
            was_called = False
            for key in np.ndindex(*data.shape):
                was_called = True
                np.testing.assert_array_equal(actual[key], data[key])
            assert was_called
        else:
            np.testing.assert_array_equal(prop[strides].view(np.ndarray), data)

    assert prop.in_memory == in_memory
    assert prop.ragged == ragged

    if in_memory:
        prop.realize_to_hdf5(hdf5_file[parent.name])
        if len(data_shape) == 0:
            prop[...] = data
            if data.dtype == "object":
                actual = prop[...]
                was_called = False
                for key in np.ndindex(*data.shape):
                    was_called = True
                    if prop.datatype == "str":
                        np.testing.assert_array_equal(actual, data[key])
                    else:
                        np.testing.assert_array_equal(actual[key], data[key])
                assert was_called
            else:
                np.testing.assert_array_equal(prop[...], data)
        else:
            prop[strides] = data
            if data.dtype == "object":
                actual = prop[strides]
                was_called = False
                for key in np.ndindex(*data.shape):
                    was_called = True
                    np.testing.assert_array_equal(actual[key], data[key])
                assert was_called
            else:
                np.testing.assert_array_equal(prop[strides].view(np.ndarray), data)
        assert not prop.in_memory
    prop.read_into_memory()
    if len(data_shape) == 0:
        prop[...] = data
        if data.dtype == "object":
            actual = prop[...]
            was_called = False
            for key in np.ndindex(*data.shape):
                was_called = True
                np.testing.assert_array_equal(actual[key], data[key])
            assert was_called
        else:
            np.testing.assert_array_equal(prop[...], data)
    else:
        prop[strides] = data
        if data.dtype == "object":
            actual = prop[strides]
            was_called = False
            for key in np.ndindex(*data.shape):
                was_called = True
                np.testing.assert_array_equal(actual[key], data[key])
            assert was_called
        else:
            np.testing.assert_array_equal(prop[strides].view(np.ndarray), data)
    assert prop.in_memory

    hdf5_file.close()


def test_new_in_memory_property_starts_memory_backed():
    prop = escdf.Property("p1", "f8", (3,))
    assert prop.hdf5_location is None
    assert prop.in_memory is True


def test_new_hdf5_property_starts_hdf5_native(hdf5_file_path):
    hdf5_file = h5py.File(hdf5_file_path, "r+")
    prop = escdf.Property("p1", "f8", (3,), hdf5group=hdf5_file)
    assert prop.hdf5_location is not None
    assert prop.in_memory is False
    hdf5_file.close()


def test_loaded_property_starts_hdf5_native(hdf5_file_path):
    hdf5_file = h5py.File(hdf5_file_path, "r+")
    prop, parent, root = make_hdf5_property_with_logical_context(
        escdf,
        hdf5_file,
        "p1_parent",
        "p1",
        "f8",
        (3,),
        in_memory=False,
    )
    prop[...] = np.array([1.0, 2.0, 3.0], dtype=np.float64)

    loaded = escdf.Property.load(h5_dataset=prop.h5_dataset)
    assert loaded.hdf5_location is not None
    assert loaded.in_memory is False
    hdf5_file.close()


def test_read_into_memory_sets_backing_state_to_memory(hdf5_file_path):
    hdf5_file = h5py.File(hdf5_file_path, "r+")
    prop, parent, root = make_hdf5_property_with_logical_context(
        escdf,
        hdf5_file,
        "p1_parent",
        "p1",
        "f8",
        (3,),
        in_memory=False,
    )
    prop[...] = np.array([1.0, 2.0, 3.0], dtype=np.float64)

    prop.read_into_memory()

    assert prop.hdf5_location is None
    assert prop.in_memory is True
    np.testing.assert_allclose(prop[...], np.array([1.0, 2.0, 3.0]))
    hdf5_file.close()


def test_hdf5_location_object_compares_same_location(hdf5_file_path):
    hdf5_file = h5py.File(hdf5_file_path, "r+")
    prop1, parent, root = make_hdf5_property_with_logical_context(
        escdf,
        hdf5_file,
        f"p1_parent",
        "p1",
        "f8",
        (3,),
        in_memory=False,
    )
    prop1[...] = np.array([1.0, 2.0, 3.0], dtype=np.float64)

    prop2 = escdf.Property.load(h5_dataset=prop1.h5_dataset)

    assert prop1 is not prop2
    assert prop1.hdf5_location == prop2.hdf5_location
    assert prop1.same_backing_location_as(prop2)

    hdf5_file.close()


def test_memory_properties_do_not_have_same_backing_location():
    prop1 = escdf.Property("p1", "f8", (3,))
    prop2 = escdf.Property("p1", "f8", (3,))

    assert prop1.hdf5_location is None
    assert prop2.hdf5_location is None
    assert not prop1.same_backing_location_as(prop2)


def test_target_hdf5_location_uses_group_and_property_name(hdf5_file_path):
    hdf5_file = h5py.File(hdf5_file_path, "r+")
    group = hdf5_file.create_group("my_group")

    prop = escdf.Property("p1", "f8", (3,))
    location = prop.target_hdf5_location(group)

    assert location.file_path == os.path.realpath(os.path.abspath(str(hdf5_file_path)))
    assert location.object_path == "/my_group/p1"

    hdf5_file.close()


def test_assignment_to_loaded_native_property_writes_through_when_logical_and_backing_match(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        escdf.ESCDF,
        "get_or_prompt_attribution_name",
        staticmethod(lambda **kwargs: "unit_test_user"),
    )

    file_path = tmp_path / "native_assignment.h5"

    f = escdf.ESCDF()
    md = escdf.Dataset("meta1", "scalar", "Scalar metadata")
    md.value = 2.0
    md.unit = "g"
    f.add_metadata(md)
    f.write_to_disk(str(file_path))

    loaded = escdf.ESCDF.load(str(file_path), readonly=False)
    loaded_md = loaded.metadata["meta1"]

    assert loaded_md.value.can_write_through_current_hdf5_backing()

    loaded_md.value[...] = 5.0

    assert not loaded_md.value.in_memory
    assert loaded_md.value[...] == 5.0

    with h5py.File(file_path, "r") as h5_file:
        assert h5_file["meta1"]["value"][()] == 5.0


def test_assignment_to_attached_hdf5_backed_property_materializes_and_preserves_source(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        escdf.ESCDF,
        "get_or_prompt_attribution_name",
        staticmethod(lambda **kwargs: "unit_test_user"),
    )

    source_path = tmp_path / "source_assignment.h5"

    source = escdf.ESCDF()
    md = escdf.Dataset("meta1", "scalar", "Scalar metadata")
    md.value = 2.0
    md.unit = "g"
    source.add_metadata(md)
    source.write_to_disk(str(source_path))

    loaded = escdf.ESCDF.load(str(source_path), readonly=False)
    loaded_md = loaded.metadata["meta1"]

    target = escdf.ESCDF()
    target.add_metadata(loaded_md)
    attached_md = target.metadata["meta1"]

    assert not attached_md.value.can_write_through_current_hdf5_backing()
    assert attached_md.value.same_backing_location_as(loaded_md.value)

    attached_md.value[...] = 9.0

    assert attached_md.value.in_memory
    assert attached_md.value.hdf5_location is None
    assert attached_md.value[...] == 9.0

    assert not loaded_md.value.in_memory
    assert loaded_md.value[...] == 2.0

    with h5py.File(source_path, "r") as h5_file:
        assert h5_file["meta1"]["value"][()] == 2.0


def test_assignment_to_removed_hdf5_backed_property_materializes_and_preserves_source(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        escdf.ESCDF,
        "get_or_prompt_attribution_name",
        staticmethod(lambda **kwargs: "unit_test_user"),
    )

    file_path = tmp_path / "removed_assignment.h5"

    f = escdf.ESCDF()
    md = escdf.Dataset("meta1", "scalar", "Scalar metadata")
    md.value = 2.0
    md.unit = "g"
    f.add_metadata(md)
    f.write_to_disk(str(file_path))

    loaded = escdf.ESCDF.load(str(file_path), readonly=False)
    removed = loaded.remove_metadata("meta1")

    assert removed.logical_parent is None
    assert not removed.value.can_write_through_current_hdf5_backing()

    removed.value[...] = 7.0

    assert removed.value.in_memory
    assert removed.value.hdf5_location is None
    assert removed.value[...] == 7.0

    with h5py.File(file_path, "r") as h5_file:
        assert h5_file["meta1"]["value"][()] == 2.0


def test_memory_property_is_not_closed():
    """A memory-backed property has no HDF5 handle to close."""
    prop = escdf.Property("p1", "f8", (3,))
    prop[...] = np.array([1.0, 2.0, 3.0])

    assert prop.in_memory
    assert prop.is_closed is False
    np.testing.assert_array_equal(prop[...], [1.0, 2.0, 3.0])


def test_open_hdf5_property_is_not_closed(hdf5_file_path):
    """An HDF5 property reports an open handle while its file is open."""
    with h5py.File(hdf5_file_path, "r+") as h5_file:
        group = h5_file.create_group("parent")
        prop = escdf.Property("p1", "f8", (3,), hdf5group=group)

        assert prop.in_memory is False
        assert prop.is_closed is False
        assert prop.hdf5_location.object_path == "/parent/p1"
        np.testing.assert_array_equal(prop[...], [0.0, 0.0, 0.0])


def test_closed_hdf5_property_rejects_data_access(hdf5_file_path):
    """A closed dataset handle raises a clear error on HDF5-dependent access."""
    with h5py.File(hdf5_file_path, "r+") as h5_file:
        group = h5_file.create_group("parent")
        prop = escdf.Property("p1", "f8", (3,), hdf5group=group)
        assert prop.is_closed is False

    # Closing the owning file invalidates the cached dataset handle.
    assert prop.in_memory is False
    assert prop.is_closed is True

    with pytest.raises(RuntimeError, match="closed HDF5 handle"):
        _ = prop[...]

    with pytest.raises(RuntimeError, match="closed HDF5 handle"):
        prop[...] = np.array([1.0, 2.0, 3.0])

    with pytest.raises(RuntimeError, match="closed HDF5 handle"):
        prop.read_into_memory()

    with pytest.raises(RuntimeError, match="closed HDF5 handle"):
        _ = prop.hdf5_location

    # Metadata held on the wrapper remains inspectable.
    assert prop.name == "p1"
    assert prop.datatype == "f8"
    assert prop.shape == (3,)


@pytest.mark.parametrize(
    "shape, index, value, expected",
    [
        ((5,), slice(None, 3), "V", ["V", "V", "V", "", ""]),
        ((5,), slice(None, 3), ["V"], ["V", "V", "V", "", ""]),
        ((5,), slice(3, None), ["A", "mV"], ["", "", "", "A", "mV"]),
        ((), Ellipsis, "V", "V"),
        ((2, 2), (slice(None), 0), "X+", [["X+", ""], ["X+", ""]]),
    ],
)
def test_string_array_broadcasts_by_shape(shape, index, value, expected):
    array = escdf.escdf_property.StringArray(shape)
    array[index] = value

    assert array.tolist() == expected


@pytest.mark.parametrize(
    "shape, index, value",
    [
        ((), Ellipsis, ["V", "A"]),
        ((5,), slice(None, 3), ["V", "A"]),
    ],
)
def test_string_array_rejects_value_that_does_not_fit_shape(shape, index, value):
    # A sequence must never be stored whole inside a single element.
    array = escdf.escdf_property.StringArray(shape)

    with pytest.raises(ValueError):
        array[index] = value


def test_scalar_string_property_rejects_list_of_strings():
    dataset = escdf.Dataset("ds", "scalar", "Scalar string test")

    with pytest.raises(ValueError):
        dataset.unit = ["V", "A"]


@pytest.mark.parametrize(
    "datatype, value",
    [
        ("u1", 3.0),
        ("u1", np.array([0, 255], dtype=np.int64)),
        ("u1", np.array([True, False])),
        ("i1", np.array([-128.0, 127.0])),
        ("u8", np.array([2**64 - 1], dtype=np.uint64)),
        ("i8", np.array([2**63 - 1], dtype=np.uint64)),
        ("f4", np.array([1.5, np.nan, np.inf])),
        ("f4", np.array([-np.inf, float(np.finfo(np.float32).max)])),
        ("f8", np.array([2**53], dtype=np.int64)),
        ("c8", np.array([1.5 - 2.25j, complex(np.nan, 1.0)])),
        ("f8", np.array([1.0 + 0.0j])),
    ],
)
def test_exact_assignment_emits_no_lossy_conversion_warning(datatype, value):
    prop = escdf.Property("p", datatype, np.shape(value))

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        prop[...] = value

    np.testing.assert_array_equal(prop[...], value)


@pytest.mark.parametrize(
    "datatype, value, expected",
    [
        ("u1", 1.5, 1),
        ("u1", -0.5, 0),
        ("u1", 255.999, 255),
        ("i4", np.array([2.0, -2.7]), [2, -2]),
        ("u1", 1.0 + 2.0j, 1),
        ("f4", 0.1, np.float32(0.1)),
        ("f8", np.array([1.0 + 2.0j]), [1.0]),
        ("f8", np.array([2**53 + 1], dtype=np.int64), [2.0**53]),
        ("c8", 0.1 + 0.2j, np.complex64(0.1 + 0.2j)),
    ],
)
def test_lossy_assignment_warns_and_stores_converted_values(
    datatype, value, expected
):
    prop = escdf.Property("p", datatype, np.shape(value))

    with pytest.warns(escdf.LossyConversionWarning, match="property p"):
        prop[...] = value

    np.testing.assert_array_equal(prop[...], expected)


@pytest.mark.parametrize(
    "datatype, value, message",
    [
        ("u1", np.int64(300), "from 0 to 255"),
        ("u1", np.array([1, -1], dtype=np.int64), "from 0 to 255"),
        ("i1", 128.0, "from -128 to 127"),
        ("u8", 2.0**64, None),
        ("i8", 2.0**63, None),
        ("i8", np.array([2**63], dtype=np.uint64), None),
        ("u1", np.nan, "NaN or infinite"),
        ("i4", np.array([1.0, -np.inf]), "NaN or infinite"),
        ("u1", complex(np.nan, 0.0), "NaN or infinite"),
        ("f4", 1e300, "magnitudes up to"),
        ("f4", np.array([1.0, -1e39]), "magnitudes up to"),
        ("c8", complex(1.0, 1e300), "magnitudes up to"),
    ],
)
def test_out_of_range_or_non_finite_assignment_raises(
    datatype, value, message
):
    # Out-of-range and non-finite values have no meaningful integer
    # representation (NumPy would wrap them), and finite values too large
    # for a floating-point type would become infinite. Both are rejected
    # and the stored data is left unchanged.
    prop = escdf.Property("p", datatype, np.shape(value))
    prop[...] = np.zeros(np.shape(value))

    with pytest.raises(ValueError, match=message):
        prop[...] = value

    np.testing.assert_array_equal(prop[...], np.zeros(np.shape(value)))


def test_lossy_assignment_writing_through_to_hdf5_warns(tmp_path, monkeypatch):
    monkeypatch.setattr(
        escdf.ESCDF,
        "get_or_prompt_attribution_name",
        staticmethod(lambda **kwargs: "unit_test_user"),
    )

    file_path = tmp_path / "lossy_write_through.h5"

    f = escdf.ESCDF()
    md = escdf.Dataset("meta1", "scalar", "Scalar metadata")
    md.value = 2.0
    md.unit = "g"
    f.add_metadata(md)
    f.write_to_disk(str(file_path))

    loaded = escdf.ESCDF.load(str(file_path), readonly=False)
    loaded_md = loaded.metadata["meta1"]

    assert loaded_md.value.datatype == "f4"
    assert loaded_md.value.can_write_through_current_hdf5_backing()

    with pytest.warns(escdf.LossyConversionWarning, match="property value"):
        loaded_md.value[...] = 0.1

    assert not loaded_md.value.in_memory
    with h5py.File(file_path, "r") as h5_file:
        assert h5_file["meta1"]["value"][()] == np.float32(0.1)
