resource "aws_glue_catalog_table" "lake_gias_links" {
  database_name = "lake"
  name          = "gias_links"
  description   = "GIAS links between URNs from the latest snapshot, one row per link as published (usually once from each side), with direction and kind (plain, merger, split, other)"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/gias_links/"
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
      name = "urn"
      type = "string"
    }
    columns {
      name = "link_urn"
      type = "string"
    }
    columns {
      name = "link_name"
      type = "string"
    }
    columns {
      name = "link_type"
      type = "string"
    }
    columns {
      name = "link_direction"
      type = "string"
    }
    columns {
      name = "link_kind"
      type = "string"
    }
    columns {
      name = "link_established_date"
      type = "date"
    }
    columns {
      name = "snapshot"
      type = "string"
    }
  }
}
