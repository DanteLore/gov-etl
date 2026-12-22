resource "aws_glue_catalog_table" "lake_nomis_census_travel_method" {
  database_name = "lake"
  name          = "nomis_census_travel_method"
  description   = "Census 2021 method used to travel to work (TS061), by output area, LSOA, MSOA, ward and local authority, England and Wales, with local authority and town"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in nomis_census_lake/lake_topic.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/nomis_census_travel_method/"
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
      name = "total"
      type = "int"
    }

    columns {
      name = "work_from_home"
      type = "int"
    }

    columns {
      name = "underground_metro_tram"
      type = "int"
    }

    columns {
      name = "train"
      type = "int"
    }

    columns {
      name = "bus_coach"
      type = "int"
    }

    columns {
      name = "taxi"
      type = "int"
    }

    columns {
      name = "motorcycle"
      type = "int"
    }

    columns {
      name = "car_driver"
      type = "int"
    }

    columns {
      name = "car_passenger"
      type = "int"
    }

    columns {
      name = "bicycle"
      type = "int"
    }

    columns {
      name = "on_foot"
      type = "int"
    }

    columns {
      name = "other"
      type = "int"
    }

    columns {
      name = "geography_level"
      type = "string"
    }
  }
}
