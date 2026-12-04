resource "aws_glue_catalog_table" "dfe_ks2_schools_values" {
  database_name = "incoming"
  name          = "dfe_ks2_schools_values"
  description   = "DfE key stage 2 attainment, school-level data sets from EES (performance and school information), long: one row per published value; z (not applicable) left out. Partitioned by EES release"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_ks2_schools_values/"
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
      name = "source_file"
      type = "string"
    }
    columns {
      name = "source_row"
      type = "int"
    }
    columns {
      name = "time_period"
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
      name = "school_name"
      type = "string"
    }
    columns {
      name = "breakdown_topic"
      type = "string"
    }
    columns {
      name = "breakdown"
      type = "string"
    }
    columns {
      name = "subject"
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
    name = "release"
    type = "string"
  }
}
