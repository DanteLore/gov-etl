resource "aws_glue_catalog_table" "lake_dfe_school_capacity" {
  database_name = "lake"
  name          = "dfe_school_capacity"
  description   = "DfE School capacity (SCAP, May survey): one row per state-funded mainstream school in England x SCAP year from 2009/10: net capacity, pupils on roll, unfilled places and planning areas, with URN and LAESTAB"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in dfe_school_capacity/lake_dfe_school_capacity.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_school_capacity/"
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
      name = "education_phase"
      type = "string"
    }
    columns {
      name = "school_phase"
      type = "string"
    }
    columns {
      name = "net_capacity"
      type = "int"
    }
    columns {
      name = "primary_capacity"
      type = "int"
    }
    columns {
      name = "secondary_capacity"
      type = "int"
    }
    columns {
      name = "pupils_on_roll"
      type = "int"
    }
    columns {
      name = "unfilled_places"
      type = "int"
    }
    columns {
      name = "percent_unfilled_places"
      type = "double"
    }
    columns {
      name = "pupils_over_capacity"
      type = "int"
    }
    columns {
      name = "percent_pupils_over_capacity"
      type = "double"
    }
    columns {
      name = "primary_planning_area_code"
      type = "string"
    }
    columns {
      name = "secondary_planning_area_code"
      type = "string"
    }
    columns {
      name = "rows_for_laestab"
      type = "int"
    }
    columns {
      name = "suppression_codes"
      type = "map<string,string>"
    }
    columns {
      name = "release"
      type = "string"
    }
  }
}
