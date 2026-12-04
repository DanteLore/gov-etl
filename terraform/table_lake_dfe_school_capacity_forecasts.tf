resource "aws_glue_catalog_table" "lake_dfe_school_capacity_forecasts" {
  database_name = "lake"
  name          = "dfe_school_capacity_forecasts"
  description   = "LA pupil forecasts from the DfE SCAP survey, every vintage (May 2013-2018, 2019, 2021-2025): one row per planning area or LA x phase x vintage x year forecast x NC year group, with the outturn alongside"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in dfe_school_capacity/lake_dfe_school_capacity_forecasts.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_school_capacity_forecasts/"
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
      name = "forecast_made_survey_year"
      type = "int"
    }
    columns {
      name = "forecast_made_academic_year"
      type = "string"
    }
    columns {
      name = "forecast_for_year"
      type = "string"
    }
    columns {
      name = "forecast_for_year_end"
      type = "int"
    }
    columns {
      name = "years_ahead"
      type = "int"
    }
    columns {
      name = "is_actual"
      type = "boolean"
    }
    columns {
      name = "area_type"
      type = "string"
    }
    columns {
      name = "area_code"
      type = "string"
    }
    columns {
      name = "area_name"
      type = "string"
    }
    columns {
      name = "old_la_code"
      type = "string"
    }
    columns {
      name = "la_name"
      type = "string"
    }
    columns {
      name = "education_phase"
      type = "string"
    }
    columns {
      name = "nc_year_group"
      type = "string"
    }
    columns {
      name = "nc_year_group_order"
      type = "int"
    }
    columns {
      name = "cohort_reception_entry_year"
      type = "int"
    }
    columns {
      name = "pupils"
      type = "int"
    }
    columns {
      name = "suppression_code"
      type = "string"
    }
    columns {
      name = "forecast_hdc_places"
      type = "int"
    }
    columns {
      name = "forecast_hif_places"
      type = "int"
    }
    columns {
      name = "actual_pupils"
      type = "int"
    }
    columns {
      name = "actual_area_name"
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
