resource "aws_glue_catalog_table" "lake_census_areas" {
  database_name = "lake"
  name          = "census_areas"
  description   = "Census 2021 areas in England and Wales (output area, LSOA, MSOA, ward, local authority), one row per area, with local authority, region and town (built-up area)"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in nomis_census_lake/lake_census_areas.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/census_areas/"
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
      name = "la_code"
      type = "string"
    }

    columns {
      name = "la_name"
      type = "string"
    }

    columns {
      name = "region_name"
      type = "string"
    }

    columns {
      name = "town_code"
      type = "string"
    }

    columns {
      name = "town_name"
      type = "string"
    }

    columns {
      name = "town_share"
      type = "double"
    }

    columns {
      name = "lsoa_code"
      type = "string"
    }

    columns {
      name = "msoa_code"
      type = "string"
    }

    columns {
      name = "output_areas"
      type = "int"
    }

    columns {
      name = "residents_16_plus"
      type = "int"
    }

    columns {
      name = "geography_level"
      type = "string"
    }
  }
}
