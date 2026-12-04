resource "aws_glue_catalog_table" "lake_dfe_school_applications_offers" {
  database_name = "lake"
  name          = "dfe_school_applications_offers"
  description   = "DfE school applications and offers: one row per school (LAESTAB), phase and admission year, England, from the latest release; rebuilt in full by the loader"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_school_applications_offers/"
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
      name = "release"
      type = "string"
    }
    columns {
      name = "academic_year"
      type = "string"
    }
    columns {
      name = "admission_year"
      type = "int"
    }
    columns {
      name = "time_period"
      type = "int"
    }
    columns {
      name = "school_phase"
      type = "string"
    }
    columns {
      name = "entry_year"
      type = "string"
    }
    columns {
      name = "school_urn"
      type = "string"
    }
    columns {
      name = "school_laestab"
      type = "string"
    }
    columns {
      name = "school_name"
      type = "string"
    }
    columns {
      name = "is_pseudo_school"
      type = "boolean"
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
      name = "country_code"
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
      name = "establishment_type"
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
      name = "urban_rural"
      type = "string"
    }
    columns {
      name = "is_allthrough_school"
      type = "boolean"
    }
    columns {
      name = "no_of_preferences"
      type = "int"
    }
    columns {
      name = "no_of_preferences_99"
      type = "int"
    }
    columns {
      name = "times_put_as_any_preferred_school"
      type = "int"
    }
    columns {
      name = "times_put_as_1st_preference"
      type = "int"
    }
    columns {
      name = "times_put_as_2nd_preference"
      type = "int"
    }
    columns {
      name = "times_put_as_3rd_preference"
      type = "int"
    }
    columns {
      name = "total_number_places_offered"
      type = "int"
    }
    columns {
      name = "number_preferred_offers"
      type = "int"
    }
    columns {
      name = "number_1st_preference_offers"
      type = "int"
    }
    columns {
      name = "number_2nd_preference_offers"
      type = "int"
    }
    columns {
      name = "number_3rd_preference_offers"
      type = "int"
    }
    columns {
      name = "all_applications_from_another_la"
      type = "int"
    }
    columns {
      name = "offers_to_applicants_from_another_la"
      type = "int"
    }
    columns {
      name = "number_non_preferred_offers"
      type = "int"
    }
    columns {
      name = "proportion_1stprefs_v_1stprefoffers"
      type = "double"
    }
    columns {
      name = "proportion_1stprefs_v_totaloffers"
      type = "double"
    }
    columns {
      name = "fsm_eligible_percent"
      type = "double"
    }
    columns {
      name = "suppression_codes"
      type = "map<string,string>"
    }
  }
}
