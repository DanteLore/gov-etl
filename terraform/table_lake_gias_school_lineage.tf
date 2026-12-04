resource "aws_glue_catalog_table" "lake_gias_school_lineage" {
  database_name = "lake"
  name          = "gias_school_lineage"
  description   = "URN to school lineage: URNs joined by one-to-one plain predecessor/successor links (academy conversion, re-brokering, fresh start) share a lineage_id (the first URN); mergers and splits start new lineages, recorded in lineage_started_from / lineage_ended_by. Built by gias_load.py from the latest GIAS links"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/gias_school_lineage/"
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
      name = "lineage_id"
      type = "string"
    }
    columns {
      name = "lineage_position"
      type = "int"
    }
    columns {
      name = "lineage_length"
      type = "int"
    }
    columns {
      name = "lineage_first_urn"
      type = "string"
    }
    columns {
      name = "lineage_latest_urn"
      type = "string"
    }
    columns {
      name = "predecessor_urn"
      type = "string"
    }
    columns {
      name = "successor_urn"
      type = "string"
    }
    columns {
      name = "lineage_started_from"
      type = "string"
    }
    columns {
      name = "lineage_ended_by"
      type = "string"
    }
    columns {
      name = "predecessor_urns_outside_lineage"
      type = "array<string>"
    }
    columns {
      name = "successor_urns_outside_lineage"
      type = "array<string>"
    }
    columns {
      name = "in_gias"
      type = "boolean"
    }
    columns {
      name = "snapshot"
      type = "string"
    }
  }
}
