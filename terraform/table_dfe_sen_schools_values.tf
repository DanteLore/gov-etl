resource "aws_glue_catalog_table" "dfe_sen_schools_values" {
  database_name = "incoming"
  name          = "dfe_sen_schools_values"
  description   = "DfE Special educational needs in England, school-level files (January 2011-2019 gov.uk, 2020 on EES), long: one row per school x census x published column, value as published and the field it maps to. Partitioned by release"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_sen_schools_values/"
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
      name = "census_year"
      type = "int"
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
      name = "urn"
      type = "string"
    }
    columns {
      name = "laestab"
      type = "string"
    }
    columns {
      name = "published_field"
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
