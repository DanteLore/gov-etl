resource "aws_glue_catalog_table" "lake_dfe_school_census_year_groups" {
  database_name = "lake"
  name          = "dfe_school_census_year_groups"
  description   = "DfE January school census: headcount per school (LAESTAB), census and national curriculum year group, England, 2012 onwards"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "parquet.compression" = "SNAPPY"
  }

  # Columns in the order of the final SELECT in dfe_school_census/lake_dfe_school_census_year_groups.sql (Athena INSERT is positional)
  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_school_census_year_groups/"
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
      name = "academic_year"
      type = "string"
    }
    columns {
      name = "census_january_year"
      type = "int"
    }
    columns {
      name = "reception_entry_year"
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
      name = "year_group"
      type = "string"
    }
    columns {
      name = "year_group_order"
      type = "int"
    }
    columns {
      name = "cohort_reception_entry_year"
      type = "int"
    }
    columns {
      name = "headcount"
      type = "int"
    }
    columns {
      name = "full_time_headcount"
      type = "int"
    }
    columns {
      name = "part_time_headcount"
      type = "int"
    }
    columns {
      name = "female_headcount"
      type = "int"
    }
    columns {
      name = "male_headcount"
      type = "int"
    }
    columns {
      name = "headcount_min"
      type = "int"
    }
    columns {
      name = "headcount_max"
      type = "int"
    }
    columns {
      name = "cells_suppressed"
      type = "int"
    }
    columns {
      name = "suppression_codes"
      type = "map<string,string>"
    }
  }
}
