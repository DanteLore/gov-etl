resource "aws_glue_catalog_table" "dfe_school_capacity_school" {
  database_name = "incoming"
  name          = "dfe_school_capacity_school"
  description   = "DfE School capacity (SCAP survey, May): school-level net capacity and pupils on roll, every state-funded mainstream school in England, as published (strings) in each EES release's school file (back series from 2009/10). Partitioned by release"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_school_capacity_school/"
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
      name = "primary_planning_area_code"
      type = "string"
    }
    columns {
      name = "secondary_planning_area_code"
      type = "string"
    }
    columns {
      name = "school_laestab"
      type = "string"
    }
    columns {
      name = "school_urn"
      type = "string"
    }
    columns {
      name = "school_name"
      type = "string"
    }
    columns {
      name = "education_phase"
      type = "string"
    }
    columns {
      name = "school_phase"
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
      name = "primary_capacity"
      type = "string"
    }
    columns {
      name = "secondary_capacity"
      type = "string"
    }
    columns {
      name = "pupils_over_capacity"
      type = "string"
    }
    columns {
      name = "percent_pupils_over_capacity"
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
