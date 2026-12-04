resource "aws_glue_catalog_table" "lake_ons_population_estimates_syoa" {
  database_name = "lake"
  name          = "ons_population_estimates_syoa"
  description   = "ONS mid-year population estimates, one row per area x mid-year x sex x single year of age, England and Wales, mid-2011 onwards: LSOA and MSOA (2021 boundaries) and local authority, with the Reception entry year each age maps to. Partitioned by area_type"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in ons_population_estimates/lake_ons_population_estimates_syoa.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/ons_population_estimates_syoa/"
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
      name = "area_code"
      type = "string"
    }
    columns {
      name = "area_name"
      type = "string"
    }
    columns {
      name = "boundary_vintage"
      type = "int"
    }
    columns {
      name = "lad_code"
      type = "string"
    }
    columns {
      name = "lad_name"
      type = "string"
    }
    columns {
      name = "lad_vintage"
      type = "int"
    }
    columns {
      name = "lad_2023_code"
      type = "string"
    }
    columns {
      name = "mid_year"
      type = "int"
    }
    columns {
      name = "mid_year_date"
      type = "date"
    }
    columns {
      name = "sex"
      type = "string"
    }
    columns {
      name = "age"
      type = "int"
    }
    columns {
      name = "is_age_90_and_over"
      type = "boolean"
    }
    columns {
      name = "population"
      type = "int"
    }
    columns {
      name = "reception_entry_year"
      type = "int"
    }
    columns {
      name = "edition"
      type = "string"
    }
    columns {
      name = "published"
      type = "date"
    }
    columns {
      name = "source"
      type = "string"
    }
  }

  partition_keys {
    name = "area_type"
    type = "string"
  }
}
