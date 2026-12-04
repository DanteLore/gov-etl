resource "aws_glue_catalog_table" "ons_births" {
  database_name = "incoming"
  name          = "ons_births"
  description   = "ONS live births by mother's usual area of residence, England and Wales, as published: mid-year (July-June) LSOA, MSOA and LA user-requested files and Nomis NM_206_1 calendar-year small areas. One row per area x period x sex x mother's age group, partitioned by source"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/ons_births/"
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
      name = "sheet"
      type = "string"
    }
    columns {
      name = "source_row"
      type = "int"
    }
    columns {
      name = "published"
      type = "string"
    }
    columns {
      name = "period_type"
      type = "string"
    }
    columns {
      name = "period_label"
      type = "string"
    }
    columns {
      name = "period_end_year"
      type = "int"
    }
    columns {
      name = "area_type"
      type = "string"
    }
    columns {
      name = "boundary_vintage"
      type = "string"
    }
    columns {
      name = "area_code"
      type = "string"
    }
    columns {
      name = "area_name"
      type = "string"
    }
    columns {
      name = "la_code"
      type = "string"
    }
    columns {
      name = "la_name"
      type = "string"
    }
    columns {
      name = "sex"
      type = "string"
    }
    columns {
      name = "mother_age"
      type = "string"
    }
    columns {
      name = "births"
      type = "int"
    }
    columns {
      name = "obs_status"
      type = "string"
    }
  }

  partition_keys {
    name = "source"
    type = "string"
  }
}
