# -*- coding: utf-8 -*-
"""
ESCDF property storage primitives.

This module defines :class:`ESCDFProperty` and helper array classes used to
represent typed dataset properties in memory and on disk, including support
for ragged numeric arrays and string arrays.
"""

import h5py as h5
import numpy as np
import os
import warnings
import weakref

from .backing import HDF5Location

VERBOSE = False


def _arrays_equal_with_nan(first, second):
    """
    Return whether two arrays are equal, treating NaN as equal to NaN.

    Complex values are compared by real and imaginary parts separately, so
    a NaN in one part does not mask a difference in the other part.

    Parameters
    ----------
    first : array-like
        First array to compare.
    second : array-like
        Second array to compare.

    Returns
    -------
    bool
        ``True`` if the arrays have the same shape and equal values.
    """
    first = np.asarray(first)
    second = np.asarray(second)
    if np.iscomplexobj(first) or np.iscomplexobj(second):
        return np.array_equal(
            first.real, second.real, equal_nan=True
        ) and np.array_equal(first.imag, second.imag, equal_nan=True)
    return np.array_equal(first, second, equal_nan=True)


class ESCDFLossyConversionWarning(UserWarning):
    """
    Warning issued when assigned data cannot be stored exactly in a
    property's datatype, so the stored values differ from those assigned.
    """


NUMERIC_DATATYPES = ("u1", "u2", "u4", "u8", "i1", "i2", "i4", "i8",
                     "f4", "f8", "c8", "c16")


def _convert_for_storage(name, value, datatype):
    """
    Convert assigned data to a numeric property datatype, warning if the
    stored values differ from those assigned.

    See :func:`_convert_numeric` for the parameters and errors.

    Warns
    -----
    ESCDFLossyConversionWarning
        If the converted values differ from the assigned values, e.g. a
        fractional value stored in an integer datatype, a nonzero imaginary
        part dropped, or precision lost in a smaller floating-point type.
    """
    converted, difference = _convert_numeric(name, value, datatype)
    _warn_lossy_conversion(name, datatype, difference, stacklevel=3)
    return converted


def _warn_lossy_conversion(name, datatype, difference, stacklevel):
    """
    Issue an ESCDFLossyConversionWarning for a lossy conversion.

    Parameters
    ----------
    name : str or None
        Property name, used in the message.
    datatype : str
        Datatype the values were stored as.
    difference : tuple or None
        ``(assigned, stored)`` example of a changed value, or ``None`` if
        the conversion was exact, in which case nothing is issued.
    stacklevel : int
        Stack level of the warning relative to the caller.
    """
    if difference is None:
        return
    assigned, stored = difference
    warnings.warn(
        f"Values assigned to {_describe_target(name)} could not be stored "
        f"exactly as {datatype} (e.g. {assigned} was stored as {stored}).",
        ESCDFLossyConversionWarning,
        stacklevel=stacklevel + 1,
    )


def _describe_target(name):
    """Return a description of the assignment target for messages."""
    return "the array" if name is None else f"property {name}"


def _convert_numeric(name, value, datatype):
    """
    Convert assigned data to a numeric property datatype.

    Parameters
    ----------
    name : str or None
        Property name, used in messages.
    value : array-like
        Assigned data.
    datatype : str
        Numeric ESCDF datatype of the property.

    Returns
    -------
    converted : numpy.ndarray or object
        The data converted to ``datatype``, or ``value`` unchanged if it is
        not numeric, so that the assignment itself reports the problem.
    difference : tuple or None
        ``(assigned, stored)`` for the first value changed by the
        conversion, or ``None`` if the conversion was exact.

    Raises
    ------
    ValueError
        If an integer datatype is assigned NaN, infinite, or out-of-range
        values, which have no meaningful integer representation, or if a
        finite value is too large for a floating-point datatype.
    """
    value_array = np.asarray(value)
    if value_array.dtype.kind not in "biufc":
        return value, None
    target = np.dtype(datatype)
    if target.kind in "iu" and value_array.dtype.kind in "fc":
        real_part = value_array.real
        if not np.all(np.isfinite(real_part)):
            raise ValueError(
                f"Cannot store NaN or infinite values in {_describe_target(name)} "
                f"with integer datatype {datatype}."
            )
        # Conversion truncates toward zero, so a value is in range if its
        # truncation is. The upper bound is compared as max + 1, which is
        # exactly representable as a float where max itself may not be.
        truncated = np.trunc(real_part)
        info = np.iinfo(target)
        out_of_range = (truncated < float(info.min)) | (
            truncated >= float(info.max) + 1
        )
    elif target.kind in "iu" and value_array.dtype.kind in "iu":
        info = np.iinfo(target)
        out_of_range = (value_array < info.min) | (value_array > info.max)
    else:
        out_of_range = np.zeros(value_array.shape, dtype=bool)
    if np.any(out_of_range):
        example = value_array[out_of_range].flat[0]
        raise ValueError(
            f"Cannot store value {example} in {_describe_target(name)} with datatype "
            f"{datatype}, which holds values from {info.min} to {info.max}."
        )
    complex_warning = getattr(np, "exceptions", np).ComplexWarning
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", complex_warning)
        warnings.simplefilter("ignore", RuntimeWarning)
        converted = value_array.astype(target)
        # Converting back to the assigned datatype detects any loss,
        # including precision the assigned datatype can't distinguish
        # when the two are compared directly (e.g. large i8 against f8).
        round_trip = converted.astype(value_array.dtype)
    if target.kind in "fc":
        # A finite value that becomes infinite is out of range for the
        # smaller floating-point type, not merely rounded.
        overflowed = np.zeros(value_array.shape, dtype=bool)
        for assigned, stored in [
            (value_array.real, converted.real),
            (np.imag(value_array), np.imag(converted)),
        ]:
            overflowed |= np.isfinite(assigned) & ~np.isfinite(stored)
        if np.any(overflowed):
            example = value_array[overflowed].flat[0]
            raise ValueError(
                f"Cannot store value {example} in {_describe_target(name)} with "
                f"datatype {datatype}, which holds magnitudes up to "
                f"{np.finfo(target).max}."
            )
    differs = ~_elementwise_equal_with_nan(round_trip, value_array)
    if not np.any(differs):
        return converted, None
    index = tuple(np.argwhere(differs)[0]) if differs.ndim else ()
    return converted, (value_array[index], converted[index])


def _elementwise_equal_with_nan(first, second):
    """
    Return elementwise equality of two arrays, treating NaN as equal to NaN.

    Complex values are compared by real and imaginary parts separately.
    """
    def part_equal(a, b):
        return (a == b) | (np.isnan(a) & np.isnan(b))

    if np.iscomplexobj(first) or np.iscomplexobj(second):
        return part_equal(first.real, second.real) & part_equal(
            first.imag, second.imag
        )
    if first.dtype.kind in "fc" or second.dtype.kind in "fc":
        return part_equal(first, second)
    return first == second


class ESCDFProperty:
    """
    Typed ESCDF dataset property.

    An ``ESCDFProperty`` stores one named property belonging to an
    :class:`ESCDFDataset`. Properties can exist either fully in memory or
    as datasets backed by HDF5 storage.

    Parameters
    ----------
    name : str
        Property name.
    datatype : str
        ESCDF datatype code such as ``f8``, ``c16``, ``u8``, ``str``, or
        ``bytes``.
    shape : tuple of int
        Property shape as defined by the active specification.
    data : array-like, optional
        Initial data to assign.
    ragged : bool, optional
        If ``True``, the property stores variable-length numeric arrays.
    hdf5group : h5py.Group, optional
        Target HDF5 group in which a new on-disk dataset should be created.
    hdf5dataset : h5py.Dataset, optional
        Existing HDF5 dataset to wrap directly.

    Notes
    -----
    Properties with datatype ``str`` or ``bytes`` do not support ragged
    mode. ``bytes`` values are represented as arrays of ``uint8``.

    See Also
    --------
    ESCDFDataset
    RaggedArray
    StringArray
    """

    __slots__ = (
        "_name",
        "_datatype",
        "_shape",
        "_data",
        "_ragged",
        "_h5_dataset",
        "_logical_parent_ref",
    )

    @property
    def name(self):
        return self._name

    @property
    def datatype(self):
        return self._datatype

    @property
    def shape(self):
        return self._shape

    @property
    def ragged(self):
        return self._ragged

    @property
    def h5_dataset(self):
        return self._h5_dataset

    @property
    def is_closed(self) -> bool:
        """
        Return whether this property's HDF5 dataset handle is closed.

        Returns
        -------
        bool
            ``True`` when an HDF5-backed property has an invalid dataset
            handle. Memory-backed properties return ``False``.
        """
        return self._h5_dataset is not None and not bool(self._h5_dataset.id.valid)

    def _require_open_hdf5(self) -> None:
        """
        Require a valid HDF5 dataset handle for an HDF5-backed property.

        Raises
        ------
        RuntimeError
            If the property's HDF5 dataset handle has been closed.
        """
        if self.is_closed:
            raise RuntimeError(
                f'Property "{self.name}" has a closed HDF5 handle. '
                "Reload or explicitly rebind it before accessing its data."
            )

    @property
    def in_memory(self):
        return self.h5_dataset is None

    @property
    def logical_parent(self):
        """
        Return the logical parent dataset for this property.

        Returns
        -------
        ESCDFDataset or None
            Logical parent dataset if attached, otherwise ``None``.
        """
        if self._logical_parent_ref is None:
            return None
        return self._logical_parent_ref()

    @property
    def logical_path(self):
        """
        Return the property logical path in the current object graph.

        Returns
        -------
        str or None
            Logical path if attached through a dataset, otherwise ``None``.
        """
        parent = self.logical_parent
        if parent is None:
            return None
        parent_path = parent.logical_path
        if parent_path is None:
            return None
        return f"{parent_path}/{self.name}"

    @property
    def logical_ancestry(self):
        """
        Return the logical ancestry chain beginning with this property.

        Returns
        -------
        list
            Bottom-up logical ancestry, beginning with this property and
            ending at the top-level container if attached.
        """
        ancestry = [self]
        parent = self.logical_parent
        while parent is not None:
            ancestry.append(parent)
            parent = getattr(parent, "logical_parent", None)
        return ancestry

    @property
    def logical_root(self):
        """
        Return the root object of this property's logical graph.

        Returns
        -------
        object or None
            Root object if attached, otherwise ``self``.
        """
        ancestry = self.logical_ancestry
        return ancestry[-1] if ancestry else None

    def same_logical_location_as(self, other):
        if not hasattr(other, "logical_ancestry"):
            return False

        this_ancestry = self.logical_ancestry
        other_ancestry = other.logical_ancestry

        if len(this_ancestry) != len(other_ancestry):
            return False

        return all(a is b for a, b in zip(this_ancestry, other_ancestry))

    def expected_hdf5_location(self):
        """
        Return the HDF5 location implied by this property's logical context.

        Returns
        -------
        HDF5Location or None
            Expected HDF5 location if this property has a logical path and
            its logical root has an HDF5 backing location. Otherwise
            ``None``.

        Notes
        -----
        This is the location where this property would be considered native
        relative to its current logical object graph.
        """
        logical_path = self.logical_path
        if logical_path is None:
            return None

        root = self.logical_root
        if root is None:
            return None

        root_location = getattr(root, "hdf5_location", None)
        if root_location is None:
            return None

        return HDF5Location(
            root_location.file_path,
            logical_path,
            root_location.file_uuid,
        )

    def can_write_through_current_hdf5_backing(self):
        """
        Return whether assignment may write through to current HDF5 backing.

        Returns
        -------
        bool
            ``True`` if the property is HDF5-backed at the location implied
            by its logical context and the logical root is not read-only.
        """
        if self.in_memory:
            return False

        current_location = self.hdf5_location
        expected_location = self.expected_hdf5_location()

        if current_location is None or expected_location is None:
            return False

        if not current_location.same_location_as(expected_location):
            return False

        root = self.logical_root
        if getattr(root, "mutability_state", "editable") == "read_only":
            return False

        return True

    def __init__(
        self,
        name,
        datatype,
        shape,
        data=None,
        ragged=False,
        hdf5group: h5.Group = None,
        hdf5dataset: h5.Dataset = None,
    ):
        """
        Initialize an ESCDF property.

        Parameters
        ----------
        name : str
            Property name.
        datatype : str
            ESCDF datatype code.
        shape : tuple of int
            Property shape.
        data : array-like, optional
            Initial data to assign.
        ragged : bool, optional
            If ``True``, store variable-length numeric arrays.
        hdf5group : h5py.Group, optional
            Group in which to create a new HDF5 dataset.
        hdf5dataset : h5py.Dataset, optional
            Existing HDF5 dataset to wrap.

        Raises
        ------
        ValueError
            If an unsupported ragged datatype is requested.
        """
        self._name = name
        self._datatype = datatype
        self._shape = tuple(shape)
        self._ragged = ragged
        self._logical_parent_ref = None

        # Make sure we don't have inconsistent data
        if datatype == "str" and ragged:
            raise ValueError(
                'Properties with "str" datatypes do not support ragged arrays.'
            )
        if datatype == "bytes" and ragged:
            raise ValueError(
                'Properties with "bytes" datatypes do not support ragged arrays.'
            )

        if hdf5dataset is not None:
            self._h5_dataset = hdf5dataset
            self._data = None
            if VERBOSE:
                print("Linked Dataset to disk: {:}".format(name))
        elif hdf5group is not None:
            if datatype == "str":
                dtype = h5.special_dtype(vlen=str)
            elif datatype == "bytes":
                dtype = h5.special_dtype(vlen=np.dtype("uint8"))
            elif ragged:
                dtype = h5.vlen_dtype(datatype)
            else:
                dtype = datatype
            self._h5_dataset = hdf5group.create_dataset(name, shape, dtype)
            self.h5_dataset.attrs["data_type"] = datatype
            if VERBOSE:
                print("Dataset Created on disk: {:}".format(name))
            self._data = None
        else:
            self._h5_dataset = None
            if self.datatype == "bytes" or self.ragged:
                self._data = RaggedArray(
                    self.shape,
                    "uint8" if self.datatype == "bytes" else self.datatype,
                    name=self.name,
                )
            elif self.datatype == "str":
                self._data = StringArray(self.shape)
            else:
                self._data = np.ndarray(self.shape, self.datatype)
            if VERBOSE:
                print("Dataset Created in Memory: {:}".format(name))

        if data is not None:
            self[...] = data

    def __getitem__(self, key):
        """
        Retrieve property data by index or slice.

        Parameters
        ----------
        key : object
            NumPy-style index, slice, or ``Ellipsis``.

        Returns
        -------
        object
            Requested property data. Return type depends on the property's
            datatype and indexing operation.

        Notes
        -----
        For string datasets stored on disk, values are decoded to Python
        strings on access.
        """
        if not self.in_memory:
            self._require_open_hdf5()
            out = self.h5_dataset[key]
            if self.datatype == "str":
                decoder = np.vectorize(
                    lambda x: x.decode() if isinstance(x, (bytes, np.bytes_)) else x,
                    otypes=[object],
                )
                out = decoder(out)
                if out.shape == ():
                    out = out[()]
            return out
        else:
            return self._data[key]

    def __setitem__(self, key, value):
        """
        Assign property data by index or slice.

        Parameters
        ----------
        key : object
            NumPy-style index, slice, or ``Ellipsis``.
        value : array-like
            Data to assign.

        Raises
        ------
        ValueError
            If an integer property is assigned NaN, infinite, or
            out-of-range values, or a floating-point property is assigned
            a finite value too large for its datatype.

        Warns
        -----
        ESCDFLossyConversionWarning
            If the assigned values cannot be stored exactly in the
            property's datatype.
        """
        if self.datatype in NUMERIC_DATATYPES and not self.ragged:
            value = _convert_for_storage(self.name, value, self.datatype)
        if not self.in_memory:
            self._require_open_hdf5()
            if self.can_write_through_current_hdf5_backing():
                self.h5_dataset[key] = value
                return

            # Current backing is not the logical target, or no logical
            # target exists. Materialize to memory before mutation.
            #
            # TODO: Future implementations may realize into a native HDF5
            # target and mutate there for large out-of-core workflows.
            self.read_into_memory()

        self._data[key] = value

    @staticmethod
    def _normalize_hdf5_filename(filename):
        """
        Normalize an HDF5 filename for location comparisons.

        Parameters
        ----------
        filename : str
            HDF5 filename.

        Returns
        -------
        str
            Normalized absolute filename.
        """
        return os.path.abspath(filename)

    @staticmethod
    def _child_path(parent_path, child_name):
        """
        Construct an HDF5 child path.

        Parameters
        ----------
        parent_path : str
            Parent HDF5 path.
        child_name : str
            Child object name.

        Returns
        -------
        str
            Full HDF5 child path.
        """
        if parent_path == "/":
            return f"/{child_name}"
        return f"{parent_path.rstrip('/')}/{child_name}"

    @property
    def hdf5_location(self):
        """
        Return the current HDF5 backing location.

        Returns
        -------
        HDF5Location or None
            Current HDF5 backing location if HDF5-backed, otherwise
            ``None``.
        """
        if self.in_memory:
            return None
        self._require_open_hdf5()
        return HDF5Location.from_h5_object(self.h5_dataset)

    def target_hdf5_location(self, h5_group):
        """
        Return the HDF5 location this property would occupy in a target group.

        Parameters
        ----------
        h5_group : h5py.Group
            Target HDF5 group.

        Returns
        -------
        HDF5Location
            Expected HDF5 dataset location.
        """
        return HDF5Location.child_of_group(h5_group, self.name)

    def is_realized_at(self, h5_group):
        """
        Return whether this property is already realized at the target group.

        Parameters
        ----------
        h5_group : h5py.Group
            Target HDF5 group.

        Returns
        -------
        bool
            True if this property is HDF5-backed at exactly the target
            dataset location.
        """
        current = self.hdf5_location
        if current is None:
            return False
        return current.same_location_as(self.target_hdf5_location(h5_group))

    def same_backing_location_as(self, other):
        """
        Return whether this property has the same HDF5 backing location as
        another property.

        Parameters
        ----------
        other : object
            Object to compare against.

        Returns
        -------
        bool
            True if both properties are HDF5-backed at the same HDF5
            location.
        """
        if not hasattr(other, "hdf5_location"):
            return False

        this_location = self.hdf5_location
        other_location = other.hdf5_location

        if this_location is None or other_location is None:
            return False

        return this_location.same_location_as(other_location)

    def realize_to_hdf5(self, h5_group, strategy="auto", overwrite=False):
        """
        Realize the property into an HDF5 group.

        Parameters
        ----------
        h5_group : h5py.Group
            HDF5 group into which the property dataset should be realized.
        strategy : {'auto','memory'}, optional
            Realization strategy. The first-pass implementation supports
            only ``"memory"``, which materializes HDF5-backed data into
            memory before writing when the current backing is not already
            the target.
        overwrite : bool, optional
            If ``True``, allow an existing target dataset with the same
            name to be deleted and replaced. The first-pass default is
            ``False`` to avoid accidental overwrite.

        Notes
        -----
        Realization is target-aware. HDF5-backed properties are skipped
        only when their current backing location already matches the target
        location.
        """
        if strategy == "auto":
            strategy = "memory"
        if strategy != "memory":
            raise NotImplementedError(
                f'Realization strategy "{strategy}" is not implemented.'
            )

        if self.is_realized_at(h5_group):
            return

        if self.name in h5_group:
            if not overwrite:
                raise ValueError(
                    f'Target HDF5 group already contains dataset "{self.name}". '
                    "Use overwrite=True to replace it explicitly."
                )
            del h5_group[self.name]

        if not self.in_memory:
            # TODO: Replace this eager materialization with direct HDF5 copy
            # or streamed copy for large datasets.
            self.read_into_memory()

        # Existing write-from-memory logic follows.
        if self.in_memory:
            if self.datatype == "str":
                dtype = h5.special_dtype(vlen=str)
            elif self.datatype == "bytes":
                dtype = h5.special_dtype(vlen=np.dtype("uint8"))
            elif self.ragged:
                dtype = h5.vlen_dtype(self.datatype)
            else:
                dtype = self.datatype

            self._h5_dataset = h5_group.create_dataset(self.name, self.shape, dtype)
            self.h5_dataset.attrs["data_type"] = self.datatype

            if VERBOSE:
                print("Dataset Created on disk: {:}".format(self.name))

            if self.ragged or self.datatype == "bytes" or self.datatype == "str":
                for key in np.ndindex(self._h5_dataset.shape):
                    self._h5_dataset[key] = self._data[key]
            else:
                self._h5_dataset[...] = self._data[...]

            self._data = None
            return

        raise RuntimeError(f"Property {self.name} could not be realized to disk.")

    def set_logical_parent(self, parent):
        """
        Set the logical parent for this property.

        Parameters
        ----------
        parent : ESCDFDataset or None
            Parent dataset, or ``None`` for a free property.
        """
        self._logical_parent_ref = None if parent is None else weakref.ref(parent)

    def read_into_memory(self):
        """
        Load the property fully into memory.

        Notes
        -----
        If the property is already stored in memory, the method issues a
        warning and does nothing.
        """
        if self.in_memory:
            warnings.warn(
                "Call to the read_into_memory method is unnecessary for dataset {:} as the data is already in memory.   Data was not read.".format(
                    self.name
                )
            )
            return
        self._require_open_hdf5()
        if self.datatype == "str":
            self._data = StringArray(self.shape)
        elif self.datatype == "bytes" or self.ragged:
            self._data = RaggedArray(
                self.shape,
                "uint8" if self.datatype == "bytes" else self.datatype,
                name=self.name,
            )
        else:
            self._data = np.ndarray(self.shape, self.datatype)
        self._data[...] = self[...]
        self._h5_dataset = None
        if VERBOSE:
            print(f"Dataset Created in Memory: {self.name}")

    def repr(self):
        """
        Return a text representation of the property.

        Returns
        -------
        str
            Human-readable summary including storage mode, name, datatype,
            and shape.
        """
        return "ESCDF Property ({:}): {:}, {:}, {:}".format(
            "in memory" if self.in_memory else "on disk",
            self.name,
            self.datatype,
            self.shape,
        )

    def __repr__(self):
        return self.repr()

    @classmethod
    def load(cls, h5_file=None, h5_dataset_path=None, h5_dataset=None, readonly=True):
        """
        Load a property from an HDF5 dataset.

        Parameters
        ----------
        h5_file : str or h5py.File, optional
            Input file path or open HDF5 file handle.
        h5_dataset_path : str, optional
            Dataset path within ``h5_file``.
        h5_dataset : h5py.Dataset, optional
            HDF5 dataset to load directly.
        readonly : bool, optional
            If ``True`` and a file path is provided, open read-only. If
            ``False``, open read/write.

        Returns
        -------
        ESCDFProperty
            Loaded property.

        Raises
        ------
        ValueError
            If insufficient HDF5 location information is provided or if the
            requested object is not an HDF5 dataset.
        """
        if h5_dataset is None:
            if h5_file is None or h5_dataset_path is None:
                raise ValueError(
                    "If h5_dataset is not specified, then h5_file and h5_dataset_path must be specified."
                )
            if isinstance(h5_file, str):
                h5_file = h5.File(h5_file, "r" if readonly else "r+")
            try:
                h5_dataset = h5_file[h5_dataset_path]
            except KeyError:
                raise ValueError("Invalid Dataset Path Specified.")
            if not isinstance(h5_dataset, h5.Dataset):
                raise ValueError("Object at specified path is not a Dataset.")
        name = h5_dataset.name.split("/")[-1]
        if VERBOSE:
            print("Property Name: {:}".format(name))
        data_type = h5_dataset.attrs["data_type"]
        if isinstance(data_type, (bytes, np.bytes_)):
            data_type = data_type.decode()
        if VERBOSE:
            print("Datatype: {:}".format(data_type))
        shape = h5_dataset.shape
        if VERBOSE:
            print("Shape: {:}".format(shape))
        # Need to check if it is ragged or not.
        if (data_type in ["str", "bytes"]) or (
            h5.check_dtype(vlen=h5_dataset.dtype) is None
        ):
            ragged = False
        else:
            ragged = True
        if VERBOSE:
            print("Ragged: {:}".format(ragged))
        self = cls(name, data_type, shape, ragged=ragged, hdf5dataset=h5_dataset)
        return self


class RaggedArray(np.ndarray):
    """
    Object-array container for variable-length numeric arrays.

    Parameters
    ----------
    shape : tuple of int
        Outer array shape.
    valid_dtype : str
        Datatype that all stored array elements must safely cast to.
    name : str, optional
        Name of the property the array stores, used in messages.

    Notes
    -----
    Each entry in the array stores a one-dimensional NumPy array. Ragged
    arrays are used for ESCDF properties declared with
    ``variable_length``.
    """

    def __new__(
        cls,
        shape,
        valid_dtype,
        dtype=object,
        buffer=None,
        offset=0,
        strides=None,
        order=None,
        name=None,
    ):
        obj = super(RaggedArray, cls).__new__(
            cls, shape, dtype, buffer, offset, strides, order
        )
        obj._valid_dtype = valid_dtype
        obj._name = name
        for key in np.ndindex(*obj.shape):
            if valid_dtype == "str":
                super(RaggedArray, obj).__setitem__(key, np.array(""))
            else:
                super(RaggedArray, obj).__setitem__(key, np.zeros(0, dtype=valid_dtype))
        return obj

    def __array_finalize__(self, obj):
        if obj is None:
            return
        self._valid_dtype = obj._valid_dtype
        self._name = getattr(obj, "_name", None)

    def __setitem__(self, index, value):
        """
        Assign one or more ragged array elements.

        Parameters
        ----------
        index : object
            NumPy-style index or slice.
        value : array-like
            Value or values to assign.

        Raises
        ------
        ValueError
            If any entry is not one-dimensional, if the value does not
            supply exactly one entry per indexed element, or if an entry
            cannot be stored in the declared datatype (see
            :func:`_convert_numeric`). Nothing is stored in that case.

        Warns
        -----
        ESCDFLossyConversionWarning
            If any entry cannot be stored exactly in the declared datatype.
            One warning is issued per assignment.

        Notes
        -----
        A scalar entry is stored as a length-1 entry. Entries are never
        broadcast across elements: the value must either have the indexed
        shape, with one entry per element, or be rectangular with one extra
        trailing dimension, with one row per element.
        """
        # First see if when we do the indexing if we get to the lower level
        # arrays or if we instead are still in the object array space
        if index is Ellipsis and self[index].ndim == 0:
            index = ()
        if self[index].dtype == "object":
            # Still in the object-array space
            if not isinstance(value, np.ndarray):
                # If the item is not a numpy array, we will need to turn it
                # into one.
                try:
                    value = np.asarray(value)
                except ValueError:
                    # In this case, the data was inhomogeneous, so numpy didn't
                    # create an array for us.
                    value = np.asarray(value, dtype="object")
            # The value must supply exactly one entry per indexed element, so
            # an entry is never broadcast across elements. Either each element
            # of the value is an entry, or the value is rectangular and each
            # row along its last dimension is an entry.
            target_shape = self[index].shape
            if value.shape == target_shape:
                value_obj = np.ndarray(target_shape, dtype="object")
                for key, entry in np.ndenumerate(value):
                    value_obj[key] = entry
            elif value.ndim == len(target_shape) + 1 and value.shape[:-1] == target_shape:
                value_obj = np.ndarray(target_shape, dtype="object")
                for key in np.ndindex(*target_shape):
                    value_obj[key] = value[key]
            else:
                row_shape = "(" + ", ".join([str(size) for size in target_shape] + ["n"]) + ")"
                raise ValueError(
                    f"Cannot assign data with shape {value.shape} to ragged array "
                    f"elements with shape {target_shape}. Supply one entry per "
                    f"element (shape {target_shape}) or a rectangular array with "
                    f"one row of length n per element (shape {row_shape})."
                )
            # Convert every entry before storing any, so an invalid entry
            # leaves the array unchanged.
            assignment = np.ndarray(target_shape, dtype="object")
            difference = None
            for key, entry in np.ndenumerate(value_obj):
                assignment[key], entry_difference = self._convert_entry(
                    self._as_entry(entry)
                )
                difference = difference or entry_difference
            _warn_lossy_conversion(
                self._name, self._valid_dtype, difference, stacklevel=3
            )
            super(RaggedArray, self).__setitem__(index, assignment)
        else:
            # In the lower-level array.  In this case, we should have gotten an
            # array with the right dtype already, but it could also be a scalar
            # object array
            if isinstance(value, np.ndarray) and value.dtype == "object":
                # Check to make sure it's length 1
                if value.size != 1:
                    raise ValueError(
                        "If assigning to a specific item, it must be a standard array or a scalar object array containing a single standard array."
                    )
                value = np.atleast_1d(value)[0]
            entry, difference = self._convert_entry(self._as_entry(value))
            _warn_lossy_conversion(
                self._name, self._valid_dtype, difference, stacklevel=3
            )
            super(RaggedArray, self).__setitem__(index, entry)

    @staticmethod
    def _as_entry(item):
        """
        Return a ragged array entry as a one-dimensional array.

        Parameters
        ----------
        item : array-like
            Entry value. A scalar is treated as a length-1 entry.

        Returns
        -------
        numpy.ndarray
            One-dimensional entry array.

        Raises
        ------
        ValueError
            If the entry has more than one dimension or contains nested
            sequences.
        """
        try:
            entry = np.asarray(item)
        except ValueError as error:
            raise ValueError(
                "Each ragged array entry must be a one-dimensional array, but "
                "an entry containing nested sequences was supplied."
            ) from error
        if entry.dtype == "object" and any(np.ndim(x) != 0 for x in entry.flat):
            raise ValueError(
                "Each ragged array entry must be a one-dimensional array, but "
                "an entry containing nested sequences was supplied."
            )
        if entry.ndim == 0:
            return entry.reshape(1)
        if entry.ndim > 1:
            raise ValueError(
                "Each ragged array entry must be one-dimensional, but an entry "
                f"with shape {entry.shape} was supplied."
            )
        return entry

    def _convert_entry(self, entry):
        """
        Convert a one-dimensional entry to the declared datatype.

        Parameters
        ----------
        entry : numpy.ndarray
            One-dimensional entry.

        Returns
        -------
        converted : numpy.ndarray
            Entry converted to the declared datatype.
        difference : tuple or None
            ``(assigned, stored)`` for the first value changed by a numeric
            conversion, or ``None`` if the conversion was exact.

        Raises
        ------
        ValueError
            If a numeric entry cannot be stored in the declared datatype
            (see :func:`_convert_numeric`), or a non-numeric entry cannot
            be converted to it exactly.
        """
        is_numeric = np.dtype(self._valid_dtype).kind in "biufc"
        if is_numeric and entry.dtype.kind in "biufc":
            return _convert_numeric(self._name, entry, self._valid_dtype)
        if not self._check_casting_single_item(entry):
            raise ValueError(
                "Could not safely convert data to {:}: {:}".format(
                    self._valid_dtype, str(entry)
                )
            )
        return entry.astype(self._valid_dtype), None

    def _check_casting_single_item(self, item):
        item_array = np.asarray(item)
        item_to_valid = item_array.astype(self._valid_dtype)
        return _arrays_equal_with_nan(item_array, item_to_valid)


class StringArray(np.ndarray):
    """
    Object-array container for string-valued ESCDF properties.

    Parameters
    ----------
    shape : tuple of int
        Array shape.

    Notes
    -----
    Each entry in the array stores one Python string.
    """

    def __new__(cls, shape, buffer=None, offset=0, strides=None, order=None):
        obj = super(StringArray, cls).__new__(
            cls,
            shape,
            dtype=object,
            buffer=buffer,
            offset=offset,
            strides=strides,
            order=order,
        )
        for key in np.ndindex(*obj.shape):
            super(StringArray, obj).__setitem__(key, "")
        return obj

    def __setitem__(self, index, value):
        """
        Assign one or more string array elements.

        Parameters
        ----------
        index : object
            NumPy-style index or slice.
        value : str or array-like of str
            Value or values to assign.

        Raises
        ------
        ValueError
            If any assigned element is not a string, or if the value cannot
            be broadcast to the indexed shape.
        """
        if isinstance(value, str):
            super().__setitem__(index, value)
        else:
            value_array = np.asarray(value, dtype=object)
            if not np.all([isinstance(v, str) for v in value_array.flat]):
                raise ValueError("All elements must be strings.")
            # Assign the object array rather than the raw value so that NumPy
            # broadcasts by shape. A raw sequence would otherwise be stored
            # whole in a single element, e.g. a list in a scalar array.
            super().__setitem__(index, value_array)
