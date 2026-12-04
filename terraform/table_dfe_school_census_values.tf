resource "aws_glue_catalog_table" "dfe_school_census_values" {
  name          = "dfe_school_census_values"
  database_name = "incoming"
  table_type    = "EXTERNAL_TABLE"
  description   = "DfE January school census, school level, England, 2012 onwards: every published value as a string, one row per school and source column, partitioned by census year (January)"

  parameters = {
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_school_census_values/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
      parameters = {
        "serialization.format" = "1"
      }
    }

    columns {
      name = "source"
      type = "string"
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
      name = "source_column"
      type = "string"
    }
    columns {
      name = "column_key"
      type = "string"
    }
    columns {
      name = "value"
      type = "string"
    }
  }

  partition_keys {
    name = "census_year"
    type = "string"
  }
}
