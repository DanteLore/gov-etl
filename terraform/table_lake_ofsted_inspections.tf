resource "aws_glue_catalog_table" "lake_ofsted_inspections" {
  database_name = "lake"
  name          = "ofsted_inspections"
  description   = "Ofsted inspections of state-funded schools, one row per inspection since September 2005: dates, type, grading scheme, overall effectiveness where given, category of concern, ungraded outcome, every judgement as published (map), previous inspection, lineage"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/ofsted_inspections/"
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
      name = "inspection_number"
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
      name = "ofsted_phase"
      type = "string"
    }
    columns {
      name = "type_of_education"
      type = "string"
    }
    columns {
      name = "local_authority"
      type = "string"
    }
    columns {
      name = "postcode"
      type = "string"
    }
    columns {
      name = "inspection_type"
      type = "string"
    }
    columns {
      name = "inspection_type_grouping"
      type = "string"
    }
    columns {
      name = "event_type_grouping"
      type = "string"
    }
    columns {
      name = "inspection_start_date"
      type = "date"
    }
    columns {
      name = "inspection_end_date"
      type = "date"
    }
    columns {
      name = "publication_date"
      type = "date"
    }
    columns {
      name = "latest_publication_date"
      type = "date"
    }
    columns {
      name = "academic_year"
      type = "string"
    }
    columns {
      name = "grading_scheme"
      type = "string"
    }
    columns {
      name = "overall_effectiveness"
      type = "int"
    }
    columns {
      name = "overall_effectiveness_published"
      type = "string"
    }
    columns {
      name = "category_of_concern"
      type = "string"
    }
    columns {
      name = "ungraded_outcome"
      type = "string"
    }
    columns {
      name = "converted_to_graded"
      type = "string"
    }
    columns {
      name = "judgements"
      type = "map<string,string>"
    }
    columns {
      name = "school_context"
      type = "map<string,string>"
    }
    columns {
      name = "previous_inspection_number"
      type = "string"
    }
    columns {
      name = "previous_inspection_urn"
      type = "string"
    }
    columns {
      name = "previous_inspection_relates_to_current_school"
      type = "string"
    }
    columns {
      name = "previous_judgements"
      type = "map<string,string>"
    }
    columns {
      name = "predecessor_urn_published"
      type = "string"
    }
    columns {
      name = "lineage_id"
      type = "string"
    }
    columns {
      name = "latest_file_current_urns"
      type = "array<string>"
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
      name = "published_by"
      type = "string"
    }
  }
}
