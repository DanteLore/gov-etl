resource "aws_glue_catalog_table" "dfe_school_census_la_year_groups" {
  name          = "dfe_school_census_la_year_groups"
  database_name = "incoming"
  table_type    = "EXTERNAL_TABLE"
  description   = "DfE school census pupils by national curriculum year group and sex, by school type, for each LA, region and England, 2015/16 onwards; raw CSV as published, partitioned by EES release"

  # Raw CSV exactly as DfE publishes it, every column a string. The loader checks the header matches
  # these columns, in order, before uploading.
  parameters = {
    "classification"         = "csv"
    "skip.header.line.count" = "1"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_school_census_la_year_groups/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.serde2.OpenCSVSerde"
      parameters = {
        "separatorChar" = ","
        "quoteChar"     = "\""
      }
    }

    columns {
      name = "time_period"
      type = "string"
    }
    columns {
      name = "time_identifier"
      type = "string"
    }
    columns {
      name = "geographic_level"
      type = "string"
    }
    columns {
      name = "country_code"
      type = "string"
    }
    columns {
      name = "country_name"
      type = "string"
    }
    columns {
      name = "region_name"
      type = "string"
    }
    columns {
      name = "region_code"
      type = "string"
    }
    columns {
      name = "old_la_code"
      type = "string"
    }
    columns {
      name = "la_name"
      type = "string"
    }
    columns {
      name = "new_la_code"
      type = "string"
    }
    columns {
      name = "phase_type_grouping"
      type = "string"
    }
    columns {
      name = "sex"
      type = "string"
    }
    columns {
      name = "ncyear"
      type = "string"
    }
    columns {
      name = "full_time"
      type = "string"
    }
    columns {
      name = "part_time"
      type = "string"
    }
    columns {
      name = "headcount"
      type = "string"
    }
    columns {
      name = "fte"
      type = "string"
    }
  }

  partition_keys {
    name = "release"
    type = "string"
  }
}
