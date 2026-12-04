resource "aws_glue_catalog_table" "lake_dfe_school_census" {
  database_name = "lake"
  name          = "dfe_school_census"
  description   = "DfE January school census: one row per school (LAESTAB) and census, England, 2012 onwards; headcount, FTE, FSM, first language, ethnicity"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in dfe_school_census/lake_dfe_school_census.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_school_census/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      name                  = "parquet-stream"
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"

      parameters = {
        "serialization.format" = 1
      }
    }

    columns {
      name = "academic_year"
      type = "string"
    }
    columns {
      name = "census_january_year"
      type = "int"
    }
    columns {
      name = "reception_entry_year"
      type = "int"
    }
    columns {
      name = "urn"
      type = "string"
    }
    columns {
      name = "laestab"
      type = "string"
    }
    columns {
      name = "school_name"
      type = "string"
    }
    columns {
      name = "old_la_code"
      type = "string"
    }
    columns {
      name = "new_la_code"
      type = "string"
    }
    columns {
      name = "la_name"
      type = "string"
    }
    columns {
      name = "region_code"
      type = "string"
    }
    columns {
      name = "region_name"
      type = "string"
    }
    columns {
      name = "phase_type_grouping"
      type = "string"
    }
    columns {
      name = "is_phase_type_grouping_derived"
      type = "boolean"
    }
    columns {
      name = "is_state_funded"
      type = "boolean"
    }
    columns {
      name = "school_type"
      type = "string"
    }
    columns {
      name = "phase_of_education"
      type = "string"
    }
    columns {
      name = "type_of_establishment"
      type = "string"
    }
    columns {
      name = "denomination"
      type = "string"
    }
    columns {
      name = "admissions_policy"
      type = "string"
    }
    columns {
      name = "sex_of_school_description"
      type = "string"
    }
    columns {
      name = "urban_rural"
      type = "string"
    }
    columns {
      name = "academy_flag"
      type = "string"
    }
    columns {
      name = "trust"
      type = "string"
    }
    columns {
      name = "open_date"
      type = "string"
    }
    columns {
      name = "school_size"
      type = "string"
    }
    columns {
      name = "middle_school"
      type = "string"
    }
    columns {
      name = "all_through_school"
      type = "string"
    }
    columns {
      name = "hospital_school"
      type = "string"
    }
    columns {
      name = "parliamentary_constituency_code"
      type = "string"
    }
    columns {
      name = "parliamentary_constituency_name"
      type = "string"
    }
    columns {
      name = "ward_code"
      type = "string"
    }
    columns {
      name = "ward_name"
      type = "string"
    }
    columns {
      name = "district_code"
      type = "string"
    }
    columns {
      name = "district_name"
      type = "string"
    }
    columns {
      name = "school_postcode"
      type = "string"
    }
    columns {
      name = "headcount_of_pupils"
      type = "int"
    }
    columns {
      name = "headcount_female"
      type = "int"
    }
    columns {
      name = "headcount_male"
      type = "int"
    }
    columns {
      name = "full_time_pupils"
      type = "int"
    }
    columns {
      name = "part_time_pupils"
      type = "int"
    }
    columns {
      name = "pupils_of_compulsory_school_age_and_above"
      type = "int"
    }
    columns {
      name = "fsm_eligible"
      type = "int"
    }
    columns {
      name = "fsm_pupils_performance_tables"
      type = "int"
    }
    columns {
      name = "fsm_eligible_performance_tables"
      type = "int"
    }
    columns {
      name = "first_language_english"
      type = "int"
    }
    columns {
      name = "first_language_other_than_english"
      type = "int"
    }
    columns {
      name = "first_language_unclassified"
      type = "int"
    }
    columns {
      name = "ethnicity_any_other_asian_background"
      type = "int"
    }
    columns {
      name = "ethnicity_any_other_black_background"
      type = "int"
    }
    columns {
      name = "ethnicity_any_other_ethnic_group"
      type = "int"
    }
    columns {
      name = "ethnicity_any_other_mixed_background"
      type = "int"
    }
    columns {
      name = "ethnicity_any_other_white_background"
      type = "int"
    }
    columns {
      name = "ethnicity_arab_ethnic_group"
      type = "int"
    }
    columns {
      name = "ethnicity_bangladeshi"
      type = "int"
    }
    columns {
      name = "ethnicity_black_african"
      type = "int"
    }
    columns {
      name = "ethnicity_black_caribbean"
      type = "int"
    }
    columns {
      name = "ethnicity_chinese"
      type = "int"
    }
    columns {
      name = "ethnicity_gypsy_roma"
      type = "int"
    }
    columns {
      name = "ethnicity_indian"
      type = "int"
    }
    columns {
      name = "ethnicity_irish"
      type = "int"
    }
    columns {
      name = "ethnicity_pakistani"
      type = "int"
    }
    columns {
      name = "ethnicity_traveller_of_irish_heritage"
      type = "int"
    }
    columns {
      name = "ethnicity_white_and_asian"
      type = "int"
    }
    columns {
      name = "ethnicity_white_and_black_african"
      type = "int"
    }
    columns {
      name = "ethnicity_white_and_black_caribbean"
      type = "int"
    }
    columns {
      name = "ethnicity_white_british"
      type = "int"
    }
    columns {
      name = "ethnicity_unclassified"
      type = "int"
    }
    columns {
      name = "boarders"
      type = "int"
    }
    columns {
      name = "young_carers"
      type = "int"
    }
    columns {
      name = "dual_subsidiary_registrations"
      type = "int"
    }
    columns {
      name = "fte_pupils"
      type = "double"
    }
    columns {
      name = "fsm_eligible_percent"
      type = "double"
    }
    columns {
      name = "fsm_eligible_performance_tables_percent"
      type = "double"
    }
    columns {
      name = "first_language_other_than_english_percent"
      type = "double"
    }
    columns {
      name = "year_group_headcount_sum"
      type = "int"
    }
    columns {
      name = "year_group_cells_suppressed"
      type = "int"
    }
    columns {
      name = "source"
      type = "string"
    }
    columns {
      name = "suppression_codes"
      type = "map<string,string>"
    }
  }
}
