resource "aws_glue_catalog_table" "lake_dfe_sen_schools" {
  database_name = "lake"
  name          = "dfe_sen_schools"
  description   = "DfE special educational needs by school, one row per school x January census 2011-2026: SEN support (School Action / Action Plus before 2015), statements / EHC plans, primary need counts by category, SEN provision and units; codes null with suppression_codes"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/dfe_sen_schools/"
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
      name = "academic_year"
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
      name = "region_name"
      type = "string"
    }
    columns {
      name = "phase_type_grouping"
      type = "string"
    }
    columns {
      name = "type_of_establishment"
      type = "string"
    }
    columns {
      name = "total_pupils"
      type = "int"
    }
    columns {
      name = "sen_support"
      type = "int"
    }
    columns {
      name = "school_action"
      type = "int"
    }
    columns {
      name = "school_action_plus"
      type = "int"
    }
    columns {
      name = "sen_without_statement"
      type = "int"
    }
    columns {
      name = "statement_or_ehc_plan"
      type = "int"
    }
    columns {
      name = "sen_total"
      type = "int"
    }
    columns {
      name = "pct_sen_support"
      type = "double"
    }
    columns {
      name = "pct_statement_or_ehc_plan"
      type = "double"
    }
    columns {
      name = "primary_need"
      type = "map<string,int>"
    }
    columns {
      name = "ehc_primary_need"
      type = "map<string,int>"
    }
    columns {
      name = "sen_support_primary_need"
      type = "map<string,int>"
    }
    columns {
      name = "provision"
      type = "map<string,string>"
    }
    columns {
      name = "sen_unit"
      type = "string"
    }
    columns {
      name = "resourced_provision"
      type = "string"
    }
    columns {
      name = "sen_unit_pupils"
      type = "int"
    }
    columns {
      name = "resourced_provision_pupils"
      type = "int"
    }
    columns {
      name = "suppression_codes"
      type = "map<string,string>"
    }
    columns {
      name = "lineage_id"
      type = "string"
    }
    columns {
      name = "release"
      type = "string"
    }
    columns {
      name = "source_file"
      type = "string"
    }
  }
}
