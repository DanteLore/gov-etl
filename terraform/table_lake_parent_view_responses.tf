resource "aws_glue_catalog_table" "lake_parent_view_responses" {
  database_name = "lake"
  name          = "parent_view_responses"
  description   = "Ofsted Parent View: one row per school x period x question x answer option, % of submissions, 2018 on"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/parent_view_responses/"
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
      name = "period"
      type = "string"
    }
    columns {
      name = "period_start"
      type = "date"
    }
    columns {
      name = "period_end"
      type = "date"
    }
    columns {
      name = "period_days"
      type = "bigint"
    }
    columns {
      name = "period_basis"
      type = "string"
    }
    columns {
      name = "published_on"
      type = "date"
    }
    columns {
      name = "question_set"
      type = "string"
    }
    columns {
      name = "question_id"
      type = "string"
    }
    columns {
      name = "question_number"
      type = "string"
    }
    columns {
      name = "question_text"
      type = "string"
    }
    columns {
      name = "answer_option"
      type = "string"
    }
    columns {
      name = "answer_order"
      type = "int"
    }
    columns {
      name = "pct"
      type = "double"
    }
    columns {
      name = "value_published"
      type = "string"
    }
    columns {
      name = "value_flag"
      type = "string"
    }
    columns {
      name = "urn"
      type = "string"
    }
    columns {
      name = "laestab"
      type = "string"
    }
    columns {
      name = "lineage_id"
      type = "string"
    }
    columns {
      name = "school_name"
      type = "string"
    }
    columns {
      name = "local_authority"
      type = "string"
    }
    columns {
      name = "ofsted_region"
      type = "string"
    }
    columns {
      name = "ofsted_phase"
      type = "string"
    }
    columns {
      name = "submissions"
      type = "int"
    }
    columns {
      name = "response_rate_pct"
      type = "double"
    }
    columns {
      name = "below_response_threshold"
      type = "boolean"
    }
    columns {
      name = "source_file"
      type = "string"
    }
  }
}
