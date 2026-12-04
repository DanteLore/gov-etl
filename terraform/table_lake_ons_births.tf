resource "aws_glue_catalog_table" "lake_ons_births" {
  database_name = "lake"
  name          = "ons_births"
  description   = "ONS live births by mother's usual area of residence, England and Wales: one row per area (LSOA, MSOA, LA) x period (mid-year July-June or calendar year) x boundary vintage, with the Reception entry year"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in ons_births/lake_ons_births.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/ons_births/"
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
      name = "la_code"
      type = "string"
    }
    columns {
      name = "la_name"
      type = "string"
    }
    columns {
      name = "period_type"
      type = "string"
    }
    columns {
      name = "period_label"
      type = "string"
    }
    columns {
      name = "period_start"
      type = "date"
    }
    columns {
      name = "period_end"
      type = "date"
    }
    columns {
      name = "period_end_year"
      type = "int"
    }
    columns {
      name = "births"
      type = "int"
    }
    columns {
      name = "births_male"
      type = "int"
    }
    columns {
      name = "births_female"
      type = "int"
    }
    columns {
      name = "excludes_mother_age_unknown"
      type = "boolean"
    }
    columns {
      name = "reception_entry_year"
      type = "int"
    }
    columns {
      name = "reception_entry_year_months"
      type = "int"
    }
    columns {
      name = "is_bridged"
      type = "boolean"
    }
    columns {
      name = "bridged_from_lsoas"
      type = "int"
    }
    columns {
      name = "source"
      type = "string"
    }
    columns {
      name = "published"
      type = "date"
    }
    columns {
      name = "area_type"
      type = "string"
    }
  }
}
