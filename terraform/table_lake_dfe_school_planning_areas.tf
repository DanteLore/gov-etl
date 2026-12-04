resource "aws_glue_catalog_table" "lake_dfe_school_planning_areas" {
  database_name = "lake"
  name          = "dfe_school_planning_areas"
  description   = "Each state-funded mainstream school's primary and secondary SCAP planning areas (codes and names) in each SCAP year from 2009/10"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in dfe_school_capacity/lake_dfe_school_planning_areas.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_school_planning_areas/"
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
      name = "scap_year"
      type = "string"
    }
    columns {
      name = "scap_year_end"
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
      name = "la_name"
      type = "string"
    }
    columns {
      name = "education_phase"
      type = "string"
    }
    columns {
      name = "school_phase"
      type = "string"
    }
    columns {
      name = "primary_planning_area_code"
      type = "string"
    }
    columns {
      name = "primary_planning_area_name"
      type = "string"
    }
    columns {
      name = "primary_name_from_survey_year"
      type = "int"
    }
    columns {
      name = "secondary_planning_area_code"
      type = "string"
    }
    columns {
      name = "secondary_planning_area_name"
      type = "string"
    }
    columns {
      name = "secondary_name_from_survey_year"
      type = "int"
    }
  }
}
