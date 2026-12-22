resource "aws_glue_catalog_table" "lake_nomis_census_industry" {
  database_name = "lake"
  name          = "nomis_census_industry"
  description   = "Census 2021 residents in employment by industry (TS060), by ward, England and Wales, with local authority and town"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in nomis_census_lake/lake_topic.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/nomis_census_industry/"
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
      name = "agriculture_forestry_fishing"
      type = "int"
    }

    columns {
      name = "mining_quarrying"
      type = "int"
    }

    columns {
      name = "manufacturing"
      type = "int"
    }

    columns {
      name = "electricity_gas_steam"
      type = "int"
    }

    columns {
      name = "water_sewerage_waste"
      type = "int"
    }

    columns {
      name = "construction"
      type = "int"
    }

    columns {
      name = "wholesale_retail"
      type = "int"
    }

    columns {
      name = "transport_storage"
      type = "int"
    }

    columns {
      name = "accommodation_food"
      type = "int"
    }

    columns {
      name = "information_communication"
      type = "int"
    }

    columns {
      name = "financial_insurance"
      type = "int"
    }

    columns {
      name = "real_estate"
      type = "int"
    }

    columns {
      name = "professional_scientific"
      type = "int"
    }

    columns {
      name = "administrative_support"
      type = "int"
    }

    columns {
      name = "public_administration_defence"
      type = "int"
    }

    columns {
      name = "education"
      type = "int"
    }

    columns {
      name = "health_social_work"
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
