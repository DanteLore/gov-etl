resource "aws_glue_catalog_table" "gias_links" {
  database_name = "incoming"
  name          = "gias_links"
  description   = "DfE GIAS links extract: predecessor/successor/merger links between URNs, as published, one snapshot per load. Partitioned by snapshot (yyyy-mm-dd)"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/gias_links/"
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
      name = "link_established_date"
      type = "string"
    }
    columns {
      name = "source_row"
      type = "int"
    }
  }

  partition_keys {
    name = "snapshot"
    type = "string"
  }
}
