resource "aws_glue_catalog_table" "dfe_school_capacity_forecasts" {
  database_name = "incoming"
  name          = "dfe_school_capacity_forecasts"
  description   = "DfE School capacity (SCAP): LA pupil forecasts and actuals by planning area (and LA, region, England for EES releases) x NC year group x year, as published, long, one vintage per release (gov.uk surveys 2013-2018, EES 2019 and 2021 on). Partitioned by release"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_school_capacity_forecasts/"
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
      name = "survey_year"
      type = "int"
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
      name = "planning_area_code"
      type = "string"
    }
    columns {
      name = "planning_area_name"
      type = "string"
    }
    columns {
      name = "education_phase"
      type = "string"
    }
    columns {
      name = "nc_year_group"
      type = "string"
    }
    columns {
      name = "time_period"
      type = "string"
    }
    columns {
      name = "value_label"
      type = "string"
    }
    columns {
      name = "pupils"
      type = "string"
    }
    columns {
      name = "forecast_hdc_places"
      type = "string"
    }
    columns {
      name = "forecast_hif_places"
      type = "string"
    }
  }

  partition_keys {
    name = "release"
    type = "string"
  }
}
