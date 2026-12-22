resource "aws_glue_catalog_table" "lake_nomis_census_occupation" {
  database_name = "lake"
  name          = "nomis_census_occupation"
  description   = "Census 2021 residents in employment by occupation (TS063), by ward, England and Wales, with local authority and town"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in nomis_census_lake/lake_topic.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/nomis_census_occupation/"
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
      name = "managers_directors_senior_officials"
      type = "int"
    }

    columns {
      name = "professional"
      type = "int"
    }

    columns {
      name = "associate_professional_technical"
      type = "int"
    }

    columns {
      name = "administrative_secretarial"
      type = "int"
    }

    columns {
      name = "skilled_trades"
      type = "int"
    }

    columns {
      name = "caring_leisure_service"
      type = "int"
    }

    columns {
      name = "sales_customer_service"
      type = "int"
    }

    columns {
      name = "process_plant_machine_operatives"
      type = "int"
    }

    columns {
      name = "elementary"
      type = "int"
    }

    columns {
      name = "geography_level"
      type = "string"
    }
  }
}
