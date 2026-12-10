classdef validation_edge_cases_test < matlab.unittest.TestCase
% VALIDATION_EDGE_CASES_TEST Edge-case tests for canonical dataset validation.
%
% This test class mirrors the semantic intent of the Python
% validation_edge_cases_test.py suite using temporary specification files
% and the MATLAB escdf_dataset validation path.

    properties
        temp_folder
        original_path
        source_folder
        temp_spec_folder

        choice_specification_file
        enum_specification_file
        regex_specification_file
        dims_specification_file
        ambiguous_choice_specification_file
        value_constraints_specification_file
        requires_specification_file
        group_constraint_specification_files
    end

    methods (TestMethodSetup)
        function setupEnvironment(testCase)
            current_file_folder = fileparts(mfilename('fullpath'));
            testCase.source_folder = fullfile(current_file_folder, '..', 'escdf');
            testCase.temp_folder = tempname;
            testCase.temp_spec_folder = fullfile(testCase.temp_folder, 'specifications');
            testCase.original_path = addpath(testCase.source_folder);
            mkdir(testCase.temp_folder);
            mkdir(testCase.temp_spec_folder);

            testCase.choice_specification_file = ...
                fullfile(testCase.temp_spec_folder, 'validation_choice_spec.txt');
            testCase.enum_specification_file = ...
                fullfile(testCase.temp_spec_folder, 'validation_enum_spec.txt');
            testCase.regex_specification_file = ...
                fullfile(testCase.temp_spec_folder, 'validation_regex_spec.txt');
            testCase.dims_specification_file = ...
                fullfile(testCase.temp_spec_folder, 'validation_dims_spec.txt');
            testCase.ambiguous_choice_specification_file = ...
                fullfile(testCase.temp_spec_folder, 'validation_ambiguous_choice_spec.txt');
            testCase.value_constraints_specification_file = ...
                fullfile(testCase.temp_spec_folder, 'validation_value_constraints_spec.txt');
            testCase.requires_specification_file = ...
                fullfile(testCase.temp_spec_folder, 'validation_requires_spec.txt');

            validation_edge_cases_test.write_choice_specification( ...
                testCase.choice_specification_file);
            validation_edge_cases_test.write_enum_specification( ...
                testCase.enum_specification_file);
            validation_edge_cases_test.write_regex_specification( ...
                testCase.regex_specification_file);
            validation_edge_cases_test.write_dims_specification( ...
                testCase.dims_specification_file);
            validation_edge_cases_test.write_ambiguous_choice_specification( ...
                testCase.ambiguous_choice_specification_file);
            validation_edge_cases_test.write_value_constraints_specification( ...
                testCase.value_constraints_specification_file);
            validation_edge_cases_test.write_requires_specification( ...
                testCase.requires_specification_file);

            kinds = { ...
                'all_or_none', ...
                'exactly_one_of', ...
                'at_most_one_of', ...
                'at_least_one_of'};

            testCase.group_constraint_specification_files = ...
                cell(1, numel(kinds));

            for i = 1:numel(kinds)
                spec_name = ['validation_', kinds{i}, '_spec'];
                file_path = fullfile( ...
                    testCase.temp_spec_folder, ...
                    [spec_name, '.txt']);

                validation_edge_cases_test.write_group_constraint_specification( ...
                    file_path, spec_name, kinds{i});

                testCase.group_constraint_specification_files{i} = file_path;
            end

            escdf_dataset.reload_specification_cache();
            escdf_dataset.load_specification_directory(testCase.temp_spec_folder);
        end
    end

    methods (TestMethodTeardown)
        function teardownEnvironment(testCase)
            escdf_dataset.reload_specification_cache();

            if isfolder(testCase.temp_folder)
                rmdir(testCase.temp_folder, 's');
            end
            path(testCase.original_path);
        end
    end

    methods (Static)
        function write_choice_specification(file_path)
            fid = fopen(file_path, 'w');
            fprintf(fid, 'validation_choice_spec - v0.1.0\n');
            fprintf(fid, '--------------------------------\n');
            fprintf(fid, 'extends: activity_result\n');
            fprintf(fid, '\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'a - i8 - scalar - or:choice:ab\n');
            fprintf(fid, 'b - i8 - scalar - or:choice:ab\n');
            fprintf(fid, 'a - i8 - scalar - or:choice:ac\n');
            fprintf(fid, 'c - i8 - scalar - or:choice:ac\n');
            fprintf(fid, 'd - i8 - scalar - or:choice:d_scalar\n');
            fprintf(fid, 'd - i8 - num_vals - or:choice:d_array\n');
            fclose(fid);
        end

        function write_enum_specification(file_path)
            fid = fopen(file_path, 'w');
            fprintf(fid, 'validation_enum_spec - v0.1.0\n');
            fprintf(fid, '------------------------------\n');
            fprintf(fid, 'extends: activity_result\n');
            fprintf(fid, '\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'required_name - str - scalar\n');
            fprintf(fid, 'optional_name - str - scalar - optional\n');
            fprintf(fid, 'color - str - scalar - enum:colors\n');
            fprintf(fid, 'color_array - str - num_vals - enum:colors\n');
            fprintf(fid, '\n');
            fprintf(fid, 'enumerations\n');
            fprintf(fid, '------------\n');
            fprintf(fid, 'colors - red, green, blue\n');
            fclose(fid);
        end

        function write_regex_specification(file_path)
            fid = fopen(file_path, 'w');
            fprintf(fid, 'validation_regex_spec - v0.1.0\n');
            fprintf(fid, '-------------------------------\n');
            fprintf(fid, 'extends: activity_result\n');
            fprintf(fid, '\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'channel - str - num_channels - regex:^\\d+(R?[XYZ]{1,2}[+-])?$\n');
            fclose(fid);
        end

        function write_dims_specification(file_path)
            fid = fopen(file_path, 'w');
            fprintf(fid, 'validation_dims_spec - v0.1.0\n');
            fprintf(fid, '------------------------------\n');
            fprintf(fid, 'extends: activity_result\n');
            fprintf(fid, '\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'x - f8 - num_points\n');
            fprintf(fid, 'y - f8 - num_points\n');
            fprintf(fid, 'z - f8 - num_other_points - optional\n');
            fprintf(fid, 'm - f8 - num_rows,num_cols\n');
            fprintf(fid, 'n - f8 - num_rows,num_cols\n');
            fclose(fid);
        end

        function write_ambiguous_choice_specification(file_path)
            fid = fopen(file_path, 'w');
            fprintf(fid, 'validation_ambiguous_choice_spec - v0.1.0\n');
            fprintf(fid, '------------------------------------------\n');
            fprintf(fid, 'extends: activity_result\n');
            fprintf(fid, '\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'same - i8 - scalar - or:ambig:first\n');
            fprintf(fid, 'same - i8 - scalar - or:ambig:second\n');
            fclose(fid);
        end

        function write_value_constraints_specification(file_path)
            fid = fopen(file_path, 'w');
            fprintf(fid, 'validation_value_constraints_spec - v0.1.0\n');
            fprintf(fid, '------------------------------------------\n');
            fprintf(fid, 'extends: activity_result\n');
            fprintf(fid, '\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'positive_scalar - f8 - scalar - positive\n');
            fprintf(fid, 'nonnegative_vector - f8 - num_vals - nonnegative\n');
            fprintf(fid, 'finite_vector - f8 - num_vals - finite\n');
            fprintf(fid, 'increasing_vector - f8 - num_vals - increasing\n');
            fprintf(fid, 'strictly_increasing_vector - f8 - num_vals - strictly_increasing\n');
            fprintf(fid, 'unique_ids - u8 - num_ids - unique\n');
            fprintf(fid, 'nonempty_name - str - scalar - nonempty\n');
            fclose(fid);
        end

        function write_requires_specification(file_path)
            fid = fopen(file_path, 'w');
            fprintf(fid, 'validation_requires_spec - v0.1.0\n');
            fprintf(fid, '---------------------------------\n');
            fprintf(fid, 'extends: parameter_set\n');
            fprintf(fid, '\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'attachments - bytes - num_attachments - optional,requires:attachment_names\n');
            fprintf(fid, 'attachment_names - str - num_attachments - optional,requires:attachments\n');
            fclose(fid);
        end

        function write_group_constraint_specification(file_path, spec_name, kind)
        % Write one test-owned specification with a group presence rule.
        %
        % Parameters
        % ----------
        % file_path : char
        %     Temporary specification file path.
        % spec_name : char
        %     Specification name.
        % kind : char
        %     Group constraint kind.
            fid = fopen(file_path, 'w');
            if fid < 0
                error('Unable to create test specification: %s', file_path);
            end
            file_cleanup = onCleanup(@() fclose(fid)); %#ok<NASGU>

            fprintf(fid, '%s - v0.1.0\n', spec_name);
            fprintf(fid, '----------------------\n');
            fprintf(fid, 'extends: none\n\n');
            fprintf(fid, 'properties\n');
            fprintf(fid, '----------\n');
            fprintf(fid, 'a - f8 - scalar - optional\n');
            fprintf(fid, 'b - f8 - scalar - optional\n');
            fprintf(fid, 'c - f8 - scalar - optional\n\n');
            fprintf(fid, 'constraints\n');
            fprintf(fid, '-----------\n');
            fprintf(fid, '%s: a, b, c\n', kind);
        end

        function write_constraint_contract_spec( ...
                file_path, spec_name, parent_name, property_lines, rule_lines)
        % Write a temporary specification for constraint contract tests.
        %
        % Parameters
        % ----------
        % file_path : char
        %     Destination in the test's temporary specification folder.
        % spec_name : char
        %     Specification name.
        % parent_name : char
        %     Parent specification name, or 'none'.
        % property_lines : cell array of char
        %     Property declarations.
        % rule_lines : cell array of char
        %     Section-authored constraint lines. Empty means no section.
            fid = fopen(file_path, 'w');
            if fid < 0
                error('Could not write test spec: %s', file_path);
            end
            cleanup = onCleanup(@() fclose(fid)); %#ok<NASGU>

            fprintf(fid, '%s - v0.1.0\n', spec_name);
            fprintf(fid, '----------------------\n');
            fprintf(fid, 'extends: %s\n\n', parent_name);
            fprintf(fid, 'properties\n----------\n');
            for i = 1:numel(property_lines)
                fprintf(fid, '%s\n', property_lines{i});
            end

            if ~isempty(rule_lines)
                fprintf(fid, '\nconstraints\n-----------\n');
                for i = 1:numel(rule_lines)
                    fprintf(fid, '%s\n', rule_lines{i});
                end
            end
        end

        function write_string_attribute(loc_id, attr_name, value)
            attr_space_id = H5S.create('H5S_SCALAR');
            str_type_id = H5T.copy('H5T_C_S1');
            H5T.set_size(str_type_id, 'H5T_VARIABLE');
            attr_id = H5A.create(loc_id, attr_name, str_type_id, attr_space_id, 'H5P_DEFAULT');
            H5A.write(attr_id, str_type_id, value);
            H5A.close(attr_id);
            H5T.close(str_type_id);
            H5S.close(attr_space_id);
        end

        function write_version_attribute(loc_id, version_numbers)
            attr_type = H5T.copy('H5T_NATIVE_INT');
            attr_space = H5S.create_simple(1, numel(version_numbers), []);
            attr_id = H5A.create(loc_id, '_version', attr_type, attr_space, 'H5P_DEFAULT', 'H5P_DEFAULT');
            H5A.write(attr_id, attr_type, int32(version_numbers));
            H5A.close(attr_id);
            H5S.close(attr_space);
        end

        function write_scalar_string_dataset(group_id, dataset_name, value)
            space_id = H5S.create('H5S_SCALAR');
            str_type_id = H5T.copy('H5T_C_S1');
            H5T.set_size(str_type_id, 'H5T_VARIABLE');
            did = H5D.create(group_id, dataset_name, str_type_id, space_id, 'H5P_DEFAULT');
            H5D.write(did, str_type_id, 'H5S_ALL', 'H5S_ALL', 'H5P_DEFAULT', value);
            validation_edge_cases_test.write_string_attribute(did, 'data_type', 'str');
            H5D.close(did);
            H5T.close(str_type_id);
            H5S.close(space_id);
        end

    end

    methods (Test)
        function test_missing_required_property_fails(testCase)
            ds = escdf_dataset('d1', 'validation_enum_spec');
            ds.color = {'red'};
            ds.color_array = {'red'; 'green'};
            testCase.verifyFalse(ds.validate());
        end

        function test_optional_property_can_be_omitted(testCase)
            ds = escdf_dataset('d1', 'validation_enum_spec');
            ds.required_name = {'example'};
            ds.color = {'red'};
            ds.color_array = {'red'; 'green'};
            testCase.verifyTrue(isempty(ds.optional_name));
            testCase.verifyTrue(ds.validate());
        end

        function test_enum_scalar_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_enum_spec');
            ds.required_name = {'example'};
            ds.color = {'yellow'};
            ds.color_array = {'red'; 'green'};
            testCase.verifyFalse(ds.validate());
        end

        function test_enum_array_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_enum_spec');
            ds.required_name = {'example'};
            ds.color = {'red'};
            ds.color_array = {'red'; 'orange'};
            testCase.verifyFalse(ds.validate());
        end

        function test_enum_values_valid_pass(testCase)
            ds = escdf_dataset('d1', 'validation_enum_spec');
            ds.required_name = {'example'};
            ds.color = {'blue'};
            ds.color_array = {'red'; 'green'; 'blue'};
            testCase.verifyTrue(ds.validate());
        end

        function test_regex_valid_passes(testCase)
            ds = escdf_dataset('d1', 'validation_regex_spec');
            ds.channel = {'1X+'; '25RY-'; '100'; '32ZX-'};
            testCase.verifyTrue(ds.validate());
        end

        function test_regex_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_regex_spec');
            ds.channel = {'1X+'; 'BAD_CHANNEL'};
            testCase.verifyFalse(ds.validate());
        end

        function test_variable_dimension_consistency_passes(testCase)
            ds = escdf_dataset('d1', 'validation_dims_spec');
            ds.x = [1.0; 2.0; 3.0];
            ds.y = [4.0; 5.0; 6.0];
            ds.m = [1.0 2.0; 3.0 4.0];
            ds.n = [5.0 6.0; 7.0 8.0];
            testCase.verifyTrue(ds.validate());
        end

        function test_variable_dimension_mismatch_fails(testCase)
            ds = escdf_dataset('d1', 'validation_dims_spec');
            ds.x = [1.0; 2.0; 3.0];
            ds.y = [4.0; 5.0];
            ds.m = [1.0 2.0; 3.0 4.0];
            ds.n = [5.0 6.0; 7.0 8.0];
            testCase.verifyFalse(ds.validate());
        end

        function test_matrix_dimension_mismatch_fails(testCase)
            ds = escdf_dataset('d1', 'validation_dims_spec');
            ds.x = [1.0; 2.0];
            ds.y = [3.0; 4.0];
            ds.m = [1.0 2.0; 3.0 4.0];
            ds.n = [5.0 6.0 7.0; 8.0 9.0 10.0];
            testCase.verifyFalse(ds.validate());
        end

        function test_choice_ab_valid(testCase)
            ds = escdf_dataset('d1', 'validation_choice_spec');
            ds.a = int64(1);
            ds.b = int64(2);
            testCase.verifyTrue(ds.validate());
        end

        function test_choice_ac_valid(testCase)
            ds = escdf_dataset('d1', 'validation_choice_spec');
            ds.a = int64(1);
            ds.c = int64(3);
            testCase.verifyTrue(ds.validate());
        end

        function test_choice_missing_pair_fails(testCase)
            ds = escdf_dataset('d1', 'validation_choice_spec');
            ds.a = int64(1);
            testCase.verifyFalse(ds.validate());
        end

        function test_choice_d_scalar_valid(testCase)
            ds = escdf_dataset('d1', 'validation_choice_spec');
            ds.d = int64(1);
            testCase.verifyTrue(ds.validate());
        end

        function test_choice_d_array_valid(testCase)
            ds = escdf_dataset('d1', 'validation_choice_spec');
            ds.d = int64([1; 2; 3]);
            testCase.verifyTrue(ds.validate());
        end

        function test_explicit_ambiguous_choice_reports_invalid(testCase)
            ds = escdf_dataset('d1', 'validation_ambiguous_choice_spec');
            ds.same = int64(1);
            testCase.verifyFalse(ds.validate());
        end

        function test_loaded_extra_property_invalidates_dataset(testCase)
        % Verify that a dataset loaded with an unknown extra property is
        % marked modified and therefore fails validation.

            outfile = fullfile(testCase.temp_folder, 'modified_dataset.h5');
            file_id = H5F.create(outfile, 'H5F_ACC_TRUNC', 'H5P_DEFAULT', 'H5P_DEFAULT');

            % Root attributes
            validation_edge_cases_test.write_string_attribute(file_id, 'created_by', 'someone');
            validation_edge_cases_test.write_string_attribute(file_id, 'created_date', '2024-01-02T03:04:05.123456Z');

            % Required activities group
            H5G.create(file_id, 'activities', 'H5P_DEFAULT', 'H5P_DEFAULT', 'H5P_DEFAULT');

            % Dataset group matching validation_enum_spec
            gid = H5G.create(file_id, 'meta1', 'H5P_DEFAULT', 'H5P_DEFAULT', 'H5P_DEFAULT');
            validation_edge_cases_test.write_string_attribute(gid, '_specification_name', 'validation_enum_spec');
            validation_edge_cases_test.write_string_attribute(gid, '_descriptive_name', 'Validation metadata');
            validation_edge_cases_test.write_version_attribute(gid, [0 1 0]);

            % required_name
            space_id = H5S.create('H5S_SCALAR');
            str_type_id = H5T.copy('H5T_C_S1');
            H5T.set_size(str_type_id, 'H5T_VARIABLE');
            did = H5D.create(gid, 'required_name', str_type_id, space_id, 'H5P_DEFAULT');
            H5D.write(did, str_type_id, 'H5S_ALL', 'H5S_ALL', 'H5P_DEFAULT', 'example');
            validation_edge_cases_test.write_string_attribute(did, 'data_type', 'str');
            H5D.close(did);
            H5T.close(str_type_id);
            H5S.close(space_id);

            % color
            space_id = H5S.create('H5S_SCALAR');
            str_type_id = H5T.copy('H5T_C_S1');
            H5T.set_size(str_type_id, 'H5T_VARIABLE');
            did = H5D.create(gid, 'color', str_type_id, space_id, 'H5P_DEFAULT');
            H5D.write(did, str_type_id, 'H5S_ALL', 'H5S_ALL', 'H5P_DEFAULT', 'red');
            validation_edge_cases_test.write_string_attribute(did, 'data_type', 'str');
            H5D.close(did);
            H5T.close(str_type_id);
            H5S.close(space_id);

            % color_array
            space_id = H5S.create_simple(1, 2, []);
            str_type_id = H5T.copy('H5T_C_S1');
            H5T.set_size(str_type_id, 'H5T_VARIABLE');
            did = H5D.create(gid, 'color_array', str_type_id, space_id, 'H5P_DEFAULT');
            H5D.write(did, str_type_id, 'H5S_ALL', 'H5S_ALL', 'H5P_DEFAULT', {'red', 'green'});
            validation_edge_cases_test.write_string_attribute(did, 'data_type', 'str');
            H5D.close(did);
            H5T.close(str_type_id);
            H5S.close(space_id);

            % Unknown extra property
            extra_space = H5S.create_simple(1, 3, []);
            extra_did = H5D.create(gid, 'unexpected_field', 'H5T_IEEE_F64LE', extra_space, 'H5P_DEFAULT');
            H5D.write(extra_did, 'H5T_IEEE_F64LE', 'H5S_ALL', 'H5S_ALL', 'H5P_DEFAULT', [1.0 2.0 3.0]);
            validation_edge_cases_test.write_string_attribute(extra_did, 'data_type', 'f8');
            H5D.close(extra_did);
            H5S.close(extra_space);

            H5G.close(gid);
            H5F.close(file_id);

            loaded = escdf.load(outfile);
            md = loaded.get_metadata('meta1');

            testCase.verifyTrue(md.get_has_modified_properties());
            testCase.verifyFalse(md.validate());
        end

        function test_wrong_shape_rejected_by_assignment_or_validation(testCase)
            ds = escdf_dataset('d1', 'validation_dims_spec');
            ds.x = [1.0; 2.0; 3.0];
            ds.m = [1.0 2.0; 3.0 4.0];
            ds.n = [5.0 6.0; 7.0 8.0];

            didError = false;
            try
                ds.y = [4.0 5.0 6.0; 7.0 8.0 9.0];
            catch
                didError = true;
            end

            if didError
                testCase.verifyTrue(didError);
            else
                testCase.verifyFalse(ds.validate());
            end
        end

        function test_positive_scalar_valid(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 1.25;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {'example'};
            testCase.verifyTrue(ds.validate());
        end

        function test_positive_scalar_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 0.0;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {'example'};
            testCase.verifyFalse(ds.validate());
        end

        function test_nonnegative_vector_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 1.0;
            ds.nonnegative_vector = [0.0; -1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {'example'};
            testCase.verifyFalse(ds.validate());
        end

        function test_finite_vector_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 1.0;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; Inf; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {'example'};
            testCase.verifyFalse(ds.validate());
        end

        function test_increasing_vector_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 1.0;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 0.5; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {'example'};
            testCase.verifyFalse(ds.validate());
        end

        function test_strictly_increasing_vector_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 1.0;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 1.0; 2.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {'example'};
            testCase.verifyFalse(ds.validate());
        end

        function test_unique_ids_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 1.0;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 2]);
            ds.nonempty_name = {'example'};
            testCase.verifyFalse(ds.validate());
        end

        function test_nonempty_name_invalid_fails(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = 1.0;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {''};
            testCase.verifyFalse(ds.validate());
        end

        function test_value_constraint_failure_appears_in_report(testCase)
            ds = escdf_dataset('d1', 'validation_value_constraints_spec');
            ds.positive_scalar = -1.0;
            ds.nonnegative_vector = [0.0; 1.0; 2.0];
            ds.finite_vector = [1.0; 2.0; 3.0];
            ds.increasing_vector = [1.0; 1.0; 2.0];
            ds.strictly_increasing_vector = [1.0; 2.0; 3.0];
            ds.unique_ids = uint64([1; 2; 3]);
            ds.nonempty_name = {'example'};

            report = ds.validate(true, true);
            testCase.verifyClass(report, 'ValidationReport');
            testCase.verifyFalse(report.is_valid);
            testCase.verifyGreaterThan(numel(report.invalid_value_constraints), 0);
        end

        function test_requires_constraint_neither_present_is_valid(testCase)
            ds = escdf_dataset('d1', 'validation_requires_spec');
            testCase.verifyTrue(ds.validate());
        end

        function test_requires_constraint_both_present_is_valid(testCase)
            ds = escdf_dataset('d1', 'validation_requires_spec');
            ds.attachment_names = {'a.bin'; 'b.bin'};
            ds.attachments = {
                uint8([1; 2; 3])
                uint8([4; 5])
            };
            testCase.verifyTrue(ds.validate());
        end

        function test_requires_constraint_missing_attachment_names_fails(testCase)
            ds = escdf_dataset('d1', 'validation_requires_spec');
            ds.attachments = {
                uint8([1; 2; 3])
            };
            testCase.verifyFalse(ds.validate());
        end

        function test_requires_constraint_missing_attachments_fails(testCase)
            ds = escdf_dataset('d1', 'validation_requires_spec');
            ds.attachment_names = {'a.bin'};
            testCase.verifyFalse(ds.validate());
        end

        function test_requires_constraint_failure_appears_in_report(testCase)
            ds = escdf_dataset('d1', 'validation_requires_spec');
            ds.attachment_names = {'a.bin'};

            report = ds.validate(true, true);
            testCase.verifyClass(report, 'ValidationReport');
            testCase.verifyFalse(report.is_valid);
            testCase.verifyGreaterThan(numel(report.constraint_failures), 0);
        end

        function test_group_constraint_presence_semantics(testCase)
        % Verify the four group rules over zero through three properties.
            kinds = { ...
                'all_or_none', ...
                'exactly_one_of', ...
                'at_most_one_of', ...
                'at_least_one_of'};

            expected = logical([ ...
                1 0 0 1;  % all_or_none
                0 1 0 0;  % exactly_one_of
                1 1 0 0;  % at_most_one_of
                0 1 1 1]); % at_least_one_of

            names = {'a', 'b', 'c'};

            for i = 1:numel(kinds)
                spec_name = ['validation_', kinds{i}, '_spec'];

                for count = 0:3
                    ds = escdf_dataset( ...
                        sprintf('dataset_%d_%d', i, count), ...
                        spec_name);

                    for j = 1:count
                        ds.(names{j}) = double(j);
                    end

                    report = ds.validate(true, true);
                    expected_valid = expected(i, count + 1);

                    testCase.verifyEqual( ...
                        report.is_valid, expected_valid, ...
                        sprintf('%s with %d properties', ...
                            kinds{i}, count));

                    if ~expected_valid
                        testCase.verifyNotEmpty( ...
                            report.constraint_failures);
                        failure_kinds = cellfun( ...
                            @(item) item.constraint_kind, ...
                            report.constraint_failures, ...
                            'UniformOutput', false);
                        testCase.verifyTrue( ...
                            any(strcmp(failure_kinds, kinds{i})));
                    else
                        testCase.verifyEmpty( ...
                            report.constraint_failures);
                    end
                end
            end
        end

        function test_group_constraints_are_parsed_and_resolved(testCase)
        % Verify each temporary section produces one canonical rule.
            kinds = { ...
                'all_or_none', ...
                'exactly_one_of', ...
                'at_most_one_of', ...
                'at_least_one_of'};

            registry = SpecificationRegistry.build_default_registry();
            registry.load_from_directory(testCase.temp_spec_folder);

            for i = 1:numel(kinds)
                spec_name = ['validation_', kinds{i}, '_spec'];
                local_spec = registry.get_local(spec_name);
                resolved_spec = registry.resolve(spec_name);

                testCase.verifyEqual(numel(local_spec.constraints), 1);
                testCase.verifyEqual(numel(resolved_spec.constraints), 1);

                rule = resolved_spec.constraints(1);
                testCase.verifyEqual(rule.kind, kinds{i});
                testCase.verifyEqual( ...
                    rule.subject_properties, {'a', 'b', 'c'});
                testCase.verifyEmpty(rule.target_properties);
                testCase.verifyEqual( ...
                    rule.source_specification, spec_name);
            end
        end

        function test_exactly_one_accepts_each_individual_property(testCase)
        % Verify rule behavior is independent of property-list order.
            names = {'a', 'b', 'c'};

            for i = 1:numel(names)
                ds = escdf_dataset( ...
                    sprintf('one_source_%d', i), ...
                    'validation_exactly_one_of_spec');
                ds.(names{i}) = 1.0;

                testCase.verifyTrue(ds.validate(true));
            end
        end

        function test_rejects_malformed_group_constraint_lines(testCase)
        % Reject unsupported kinds and malformed group-rule syntax.
            bad_rules = { ...
                'unknown_rule: a, b', ...
                'paired: a, b', ...
                'all_or_none a, b', ...
                'all_or_none: a', ...
                'all_or_none: a, a', ...
                'all_or_none: a, , c'};

            for i = 1:numel(bad_rules)
                path = fullfile(testCase.temp_spec_folder, ...
                    sprintf('malformed_rule_%d.txt', i));
                validation_edge_cases_test.write_constraint_contract_spec( ...
                    path, sprintf('malformed_rule_%d', i), 'none', ...
                    {'a - f8 - scalar - optional', ...
                     'b - f8 - scalar - optional'}, ...
                    {bad_rules{i}});

                did_error = false;
                try
                    SpecificationParser.parse_file(path);
                catch
                    did_error = true;
                end
                testCase.verifyTrue(did_error, bad_rules{i});

                % Do not leave an invalid file in the shared temp folder:
                % later tests may load the entire folder.
                delete(path);
            end
        end

        function test_paired_is_not_a_supported_constraint_kind(testCase)
        % Reject a canonical kind that has no validator.
            did_error = false;
            try
                ConstraintRule('paired', {'a', 'b'}, {});
            catch
                did_error = true;
            end
            testCase.verifyTrue(did_error);
        end

        function test_group_rule_can_reference_inherited_property(testCase)
        % A rule can name a property defined by its parent specification.
            parent_path = fullfile(testCase.temp_spec_folder, ...
                'contract_parent.txt');
            child_path = fullfile(testCase.temp_spec_folder, ...
                'contract_child.txt');

            validation_edge_cases_test.write_constraint_contract_spec( ...
                parent_path, 'contract_parent', 'none', ...
                {'a - f8 - scalar - optional'}, {});
            validation_edge_cases_test.write_constraint_contract_spec( ...
                child_path, 'contract_child', 'contract_parent', ...
                {'b - f8 - scalar - optional'}, ...
                {'all_or_none: a, b'});

            registry = SpecificationRegistry();
            registry.add_local_specification( ...
                SpecificationParser.parse_file(parent_path));
            registry.add_local_specification( ...
                SpecificationParser.parse_file(child_path));

            resolved = registry.resolve('contract_child');
            testCase.verifyEqual(resolved.ancestry, ...
                {'contract_parent', 'contract_child'});
            testCase.verifyEqual( ...
                resolved.constraints(1).subject_properties, {'a', 'b'});
        end

        function test_group_rule_rejects_unknown_property(testCase)
        % Unknown property references fail after resolution.
            path = fullfile(testCase.temp_spec_folder, ...
                'unknown_constraint_name.txt');
            validation_edge_cases_test.write_constraint_contract_spec( ...
                path, 'unknown_constraint_name', 'none', ...
                {'a - f8 - scalar - optional', ...
                 'b - f8 - scalar - optional'}, ...
                {'all_or_none: a, nonexistent'});

            registry = SpecificationRegistry();
            registry.add_local_specification( ...
                SpecificationParser.parse_file(path));

            did_error = false;
            try
                registry.resolve('unknown_constraint_name');
            catch ME
                did_error = contains(ME.message, 'nonexistent');
            end
            testCase.verifyTrue(did_error);
        end

        function test_choice_and_constraints_cannot_coexist(testCase)
        % Reject interaction between choice branches and group rules,
        % including when they originate in different ancestry levels.
            parent_path = fullfile(testCase.temp_spec_folder, ...
                'choice_parent.txt');
            child_path = fullfile(testCase.temp_spec_folder, ...
                'constraint_child.txt');

            choice_lines = { ...
                'a - f8 - scalar - or:mode:first', ...
                'b - f8 - scalar - or:mode:second'};

            validation_edge_cases_test.write_constraint_contract_spec( ...
                parent_path, 'choice_parent', 'none', choice_lines, {});
            validation_edge_cases_test.write_constraint_contract_spec( ...
                child_path, 'constraint_child', 'choice_parent', ...
                {'c - f8 - scalar - optional'}, ...
                {'at_least_one_of: a, c'});

            registry = SpecificationRegistry();
            registry.add_local_specification( ...
                SpecificationParser.parse_file(parent_path));
            registry.add_local_specification( ...
                SpecificationParser.parse_file(child_path));

            did_error = false;
            try
                registry.resolve('constraint_child');
            catch ME
                did_error = contains(lower(ME.message), 'choice') && ...
                    contains(lower(ME.message), 'constraint');
            end
            testCase.verifyTrue(did_error);
        end

        function test_inline_requires_and_choice_cannot_coexist(testCase)
        % The prohibition also covers inline relational rules.
            path = fullfile(testCase.temp_spec_folder, ...
                'choice_and_requires.txt');

            validation_edge_cases_test.write_constraint_contract_spec( ...
                path, 'choice_and_requires', 'none', ...
                {'a - f8 - scalar - or:mode:first,requires:c', ...
                 'b - f8 - scalar - or:mode:second', ...
                 'c - f8 - scalar - optional'}, {});

            registry = SpecificationRegistry();
            registry.add_local_specification( ...
                SpecificationParser.parse_file(path));

            did_error = false;
            try
                registry.resolve('choice_and_requires');
            catch ME
                did_error = contains(lower(ME.message), 'choice') && ...
                    contains(lower(ME.message), 'constraint');
            end
            testCase.verifyTrue(did_error);
        end

        function test_choice_and_unrelated_constraint_can_coexist(testCase)
        % Choices and constraints may coexist if they reference disjoint
        % property names, including when the choices are inherited.
            choice_lines = { ...
                'a - f8 - scalar - or:mode:first', ...
                'b - f8 - scalar - or:mode:second'};

            standalone_lines = { ...
                'c - f8 - scalar - optional', ...
                'd - f8 - scalar - optional'};

            % Local choices and constraint.
            local_path = fullfile( ...
                testCase.temp_spec_folder, ...
                'independent_choice_and_constraint.txt');

            validation_edge_cases_test.write_constraint_contract_spec( ...
                local_path, ...
                'independent_choice_and_constraint', ...
                'none', ...
                [choice_lines, standalone_lines], ...
                {'all_or_none: c, d'});

            local_registry = SpecificationRegistry();
            local_registry.add_local_specification( ...
                SpecificationParser.parse_file(local_path));

            local_resolved = local_registry.resolve( ...
                'independent_choice_and_constraint');

            testCase.verifyTrue(isKey(local_resolved.choice_groups, 'mode'));
            testCase.verifyEqual( ...
                local_resolved.constraints(1).subject_properties, ...
                {'c', 'd'});

            % Inherited choices and child-defined constraint.
            parent_path = fullfile( ...
                testCase.temp_spec_folder, 'independent_choice_parent.txt');
            child_path = fullfile( ...
                testCase.temp_spec_folder, ...
                'independent_constraint_child.txt');

            validation_edge_cases_test.write_constraint_contract_spec( ...
                parent_path, 'independent_choice_parent', ...
                'none', choice_lines, {});

            validation_edge_cases_test.write_constraint_contract_spec( ...
                child_path, 'independent_constraint_child', ...
                'independent_choice_parent', standalone_lines, ...
                {'all_or_none: c, d'});

            inherited_registry = SpecificationRegistry();
            inherited_registry.add_local_specification( ...
                SpecificationParser.parse_file(parent_path));
            inherited_registry.add_local_specification( ...
                SpecificationParser.parse_file(child_path));

            inherited_resolved = inherited_registry.resolve( ...
                'independent_constraint_child');

            testCase.verifyTrue( ...
                isKey(inherited_resolved.choice_groups, 'mode'));
            testCase.verifyEqual( ...
                inherited_resolved.constraints(1).subject_properties, ...
                {'c', 'd'});
        end

        function test_requires_cannot_target_choice_property(testCase)
        % A standalone requires subject cannot target a choice property.
            path = fullfile( ...
                testCase.temp_spec_folder, ...
                'requires_choice_target.txt');

            validation_edge_cases_test.write_constraint_contract_spec( ...
                path, 'requires_choice_target', 'none', ...
                { ...
                    'a - f8 - scalar - or:mode:first', ...
                    'b - f8 - scalar - or:mode:second', ...
                    'c - f8 - scalar - optional,requires:a' ...
                }, {});

            registry = SpecificationRegistry();
            registry.add_local_specification( ...
                SpecificationParser.parse_file(path));

            did_error = false;
            try
                registry.resolve('requires_choice_target');
            catch ME
                did_error = ...
                    contains(ME.message, 'choice-group properties') && ...
                    contains(ME.message, 'a');
            end

            testCase.verifyTrue(did_error);
        end

    end
end