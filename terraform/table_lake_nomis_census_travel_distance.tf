resource "aws_glue_catalog_table" "lake_nomis_census_travel_distance" {
  database_name = "lake"
  name          = "nomis_census_travel_distance"
  description   = "Census 2021 distance travelled to work (TS058), by output area, LSOA, MSOA, ward and local authority, England and Wales, with local authority and town"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in nomis_census_lake/lake_topic.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/nomis_census_travel_distance/"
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
      name = "under_2km"
      type = "int"
    }

    columns {
      name = "from_2_to_5km"
      type = "int"
    }

    columns {
      name = "from_5_to_10km"
      type = "int"
    }

    columns {
      name = "from_10_to_20km"
      type = "int"
    }

    columns {
      name = "from_20_to_30km"
      type = "int"
    }

    columns {
      name = "from_30_to_40km"
      type = "int"
    }

    columns {
      name = "from_40_to_60km"
      type = "int"
    }

    columns {
      name = "km_60_and_over"
      type = "int"
    }

    columns {
      name = "work_from_home"
      type = "int"
    }

    columns {
      name = "offshore_no_fixed_place_or_abroad"
      type = "int"
    }

    columns {
      name = "geography_level"
      type = "string"
    }
  }
}
