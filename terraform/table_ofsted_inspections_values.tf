resource "aws_glue_catalog_table" "ofsted_inspections_values" {
  database_name = "incoming"
  name          = "ofsted_inspections_values"
  description   = "Ofsted state-funded school inspections management information, long: one row per inspection (or school, latest-inspections file) x published field, values as published. Sources: 2005-2015 and 2015-2019 files, monthly all-inspections year-to-date files from 2019/20, latest-inspections file. Partitioned by source"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/ofsted_inspections_values/"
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
      name = "source_kind"
      type = "string"
    }
    columns {
      name = "published_by"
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
      name = "inspection_number"
      type = "string"
    }
    columns {
      name = "field"
      type = "string"
    }
    columns {
      name = "value"
      type = "string"
    }
  }

  partition_keys {
    name = "source"
    type = "string"
  }
}
