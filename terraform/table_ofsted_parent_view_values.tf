resource "aws_glue_catalog_table" "ofsted_parent_view_values" {
  database_name = "incoming"
  name          = "ofsted_parent_view_values"
  description   = "Ofsted Parent View management information, school-level data (January 2018 on), long: one row per school x period x published answer column, value as published. Partitioned by period (the file's end date)"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/ofsted_parent_view_values/"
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
      name = "period_start"
      type = "date"
    }
    columns {
      name = "period_end"
      type = "date"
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
      name = "source_file"
      type = "string"
    }
    columns {
      name = "sheet"
      type = "string"
    }
    columns {
      name = "source_row"
      type = "int"
    }
    columns {
      name = "urn"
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
      type = "string"
    }
    columns {
      name = "response_rate"
      type = "string"
    }
    columns {
      name = "published_column"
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
      name = "value"
      type = "string"
    }
    columns {
      name = "value_scale"
      type = "string"
    }
  }

  partition_keys {
    name = "period"
    type = "string"
  }
}
