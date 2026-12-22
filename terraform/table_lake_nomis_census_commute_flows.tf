resource "aws_glue_catalog_table" "lake_nomis_census_commute_flows" {
  database_name = "lake"
  name          = "nomis_census_commute_flows"
  description   = "Census 2021 home to workplace flows (ODWP01EW) by output area, MSOA and local authority, both ends named with local authority and town, with flags for living and working in the same area"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in nomis_census_lake/lake_nomis_census_commute_flows.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/nomis_census_commute_flows/"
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
      name = "home_code"
      type = "string"
    }

    columns {
      name = "home_name"
      type = "string"
    }

    columns {
      name = "home_la_code"
      type = "string"
    }

    columns {
      name = "home_la_name"
      type = "string"
    }

    columns {
      name = "home_town_code"
      type = "string"
    }

    columns {
      name = "home_town_name"
      type = "string"
    }

    columns {
      name = "workplace_code"
      type = "string"
    }

    columns {
      name = "workplace_name"
      type = "string"
    }

    columns {
      name = "workplace_la_code"
      type = "string"
    }

    columns {
      name = "workplace_la_name"
      type = "string"
    }

    columns {
      name = "workplace_town_code"
      type = "string"
    }

    columns {
      name = "workplace_town_name"
      type = "string"
    }

    columns {
      name = "workplace_country"
      type = "string"
    }

    columns {
      name = "place_of_work"
      type = "string"
    }

    columns {
      name = "in_employment"
      type = "boolean"
    }

    columns {
      name = "works_at_workplace"
      type = "boolean"
    }

    columns {
      name = "same_area"
      type = "boolean"
    }

    columns {
      name = "same_town"
      type = "boolean"
    }

    columns {
      name = "same_local_authority"
      type = "boolean"
    }

    columns {
      name = "people"
      type = "int"
    }
  }

  partition_keys {
    name = "geography_level"
    type = "string"
  }
}
