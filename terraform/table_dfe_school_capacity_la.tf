resource "aws_glue_catalog_table" "dfe_school_capacity_la" {
  database_name = "incoming"
  name          = "dfe_school_capacity_la"
  description   = "DfE School capacity (SCAP survey, May): national, regional and LA capacity and pupils on roll by phase, as published (strings) in each EES release. Partitioned by release"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_school_capacity_la/"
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
      name = "time_period"
      type = "string"
    }
    columns {
      name = "geographic_level"
      type = "string"
    }
    columns {
      name = "region_code"
      type = "string"
    }
    columns {
      name = "region_name"
      type = "string"
    }
    columns {
      name = "old_la_code"
      type = "string"
    }
    columns {
      name = "new_la_code"
      type = "string"
    }
    columns {
      name = "la_name"
      type = "string"
    }
    columns {
      name = "education_phase"
      type = "string"
    }
    columns {
      name = "count_schools"
      type = "string"
    }
    columns {
      name = "school_places"
      type = "string"
    }
    columns {
      name = "pupils_on_roll"
      type = "string"
    }
    columns {
      name = "at_or_over_capacity_schools"
      type = "string"
    }
    columns {
      name = "pupils_over_capacity"
      type = "string"
    }
    columns {
      name = "under_capacity_schools"
      type = "string"
    }
    columns {
      name = "unfilled_places"
      type = "string"
    }
    columns {
      name = "percent_unfilled_places"
      type = "string"
    }
    columns {
      name = "source_file"
      type = "string"
    }
  }

  partition_keys {
    name = "release"
    type = "string"
  }
}
