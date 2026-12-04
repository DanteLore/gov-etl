resource "aws_glue_catalog_table" "lake_dfe_ks2_schools" {
  database_name = "lake"
  name          = "dfe_ks2_schools"
  description   = "DfE key stage 2 results by school: one row per school x KS2 year (2023-2025), RWM expected/higher %, progress, disadvantaged pupils"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_ks2_schools/"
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
      name = "ks2_year"
      type = "int"
    }
    columns {
      name = "academic_year"
      type = "string"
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
      name = "la_name"
      type = "string"
    }
    columns {
      name = "new_la_code"
      type = "string"
    }
    columns {
      name = "school_type"
      type = "string"
    }
    columns {
      name = "converter_predecessor_urn"
      type = "string"
    }
    columns {
      name = "data_basis"
      type = "string"
    }
    columns {
      name = "eligible_pupils"
      type = "int"
    }
    columns {
      name = "disadvantaged_pupils"
      type = "int"
    }
    columns {
      name = "pct_disadvantaged"
      type = "double"
    }
    columns {
      name = "pct_sen"
      type = "double"
    }
    columns {
      name = "pupils_on_roll"
      type = "int"
    }
    columns {
      name = "rwm_expected_pct"
      type = "double"
    }
    columns {
      name = "rwm_higher_pct"
      type = "double"
    }
    columns {
      name = "reading_expected_pct"
      type = "double"
    }
    columns {
      name = "reading_higher_pct"
      type = "double"
    }
    columns {
      name = "writing_expected_pct"
      type = "double"
    }
    columns {
      name = "writing_higher_pct"
      type = "double"
    }
    columns {
      name = "maths_expected_pct"
      type = "double"
    }
    columns {
      name = "maths_higher_pct"
      type = "double"
    }
    columns {
      name = "gps_expected_pct"
      type = "double"
    }
    columns {
      name = "science_expected_pct"
      type = "double"
    }
    columns {
      name = "reading_avg_scaled_score"
      type = "double"
    }
    columns {
      name = "maths_avg_scaled_score"
      type = "double"
    }
    columns {
      name = "gps_avg_scaled_score"
      type = "double"
    }
    columns {
      name = "reading_progress"
      type = "double"
    }
    columns {
      name = "reading_progress_lower_ci"
      type = "double"
    }
    columns {
      name = "reading_progress_upper_ci"
      type = "double"
    }
    columns {
      name = "writing_progress"
      type = "double"
    }
    columns {
      name = "writing_progress_lower_ci"
      type = "double"
    }
    columns {
      name = "writing_progress_upper_ci"
      type = "double"
    }
    columns {
      name = "maths_progress"
      type = "double"
    }
    columns {
      name = "maths_progress_lower_ci"
      type = "double"
    }
    columns {
      name = "maths_progress_upper_ci"
      type = "double"
    }
    columns {
      name = "disadvantaged_rwm_expected_pct"
      type = "double"
    }
    columns {
      name = "disadvantaged_rwm_higher_pct"
      type = "double"
    }
    columns {
      name = "not_disadvantaged_rwm_expected_pct"
      type = "double"
    }
    columns {
      name = "not_disadvantaged_rwm_higher_pct"
      type = "double"
    }
    columns {
      name = "rwm_expected_pct_3yr_avg"
      type = "double"
    }
    columns {
      name = "rwm_higher_pct_3yr_avg"
      type = "double"
    }
    columns {
      name = "suppression_codes"
      type = "map<string,string>"
    }
    columns {
      name = "performance_measures"
      type = "map<string,string>"
    }
    columns {
      name = "school_information"
      type = "map<string,string>"
    }
    columns {
      name = "lineage_id"
      type = "string"
    }
    columns {
      name = "release"
      type = "string"
    }
    columns {
      name = "source_file"
      type = "string"
    }
  }
}
