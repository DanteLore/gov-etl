resource "aws_glue_catalog_table" "lake_nomis_census_car_availability" {
  database_name = "lake"
  name          = "nomis_census_car_availability"
  description   = "Census 2021 households by cars or vans available (TS045), by output area, LSOA, MSOA, ward and local authority, England and Wales, with local authority and town"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in nomis_census_lake/lake_topic.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/nomis_census_car_availability/"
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
      name = "total_households"
      type = "int"
    }

    columns {
      name = "no_car"
      type = "int"
    }

    columns {
      name = "one_car"
      type = "int"
    }

    columns {
      name = "two_cars"
      type = "int"
    }

    columns {
      name = "three_or_more_cars"
      type = "int"
    }

    columns {
      name = "geography_level"
      type = "string"
    }
  }
}
