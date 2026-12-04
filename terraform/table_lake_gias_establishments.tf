resource "aws_glue_catalog_table" "lake_gias_establishments" {
  database_name = "lake"
  name          = "gias_establishments"
  description   = "GIAS establishments, one row per URN (every establishment, open and closed) from the latest snapshot, typed: identity, type, status, open/close dates and reasons, phase, ages, capacity, trust, address, postcode, easting/northing and statistical geographies"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.lake/gias_establishments/"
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
      name = "urn"
      type = "string"
    }
    columns {
      name = "laestab"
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
      name = "la_gss_code"
      type = "string"
    }
    columns {
      name = "establishment_number"
      type = "string"
    }
    columns {
      name = "establishment_name"
      type = "string"
    }
    columns {
      name = "type_of_establishment"
      type = "string"
    }
    columns {
      name = "establishment_type_group"
      type = "string"
    }
    columns {
      name = "establishment_status"
      type = "string"
    }
    columns {
      name = "reason_opened"
      type = "string"
    }
    columns {
      name = "open_date"
      type = "date"
    }
    columns {
      name = "reason_closed"
      type = "string"
    }
    columns {
      name = "close_date"
      type = "date"
    }
    columns {
      name = "phase_of_education"
      type = "string"
    }
    columns {
      name = "statutory_low_age"
      type = "int"
    }
    columns {
      name = "statutory_high_age"
      type = "int"
    }
    columns {
      name = "nursery_provision"
      type = "string"
    }
    columns {
      name = "official_sixth_form"
      type = "string"
    }
    columns {
      name = "gender"
      type = "string"
    }
    columns {
      name = "religious_character"
      type = "string"
    }
    columns {
      name = "religious_ethos"
      type = "string"
    }
    columns {
      name = "diocese"
      type = "string"
    }
    columns {
      name = "admissions_policy"
      type = "string"
    }
    columns {
      name = "school_capacity"
      type = "int"
    }
    columns {
      name = "census_date"
      type = "date"
    }
    columns {
      name = "number_of_pupils"
      type = "int"
    }
    columns {
      name = "number_of_boys"
      type = "int"
    }
    columns {
      name = "number_of_girls"
      type = "int"
    }
    columns {
      name = "percentage_fsm"
      type = "double"
    }
    columns {
      name = "trust_school_flag"
      type = "string"
    }
    columns {
      name = "trust_code"
      type = "string"
    }
    columns {
      name = "trust_name"
      type = "string"
    }
    columns {
      name = "school_sponsor_flag"
      type = "string"
    }
    columns {
      name = "school_sponsors"
      type = "string"
    }
    columns {
      name = "federation_flag"
      type = "string"
    }
    columns {
      name = "federation_code"
      type = "string"
    }
    columns {
      name = "federation_name"
      type = "string"
    }
    columns {
      name = "ukprn"
      type = "string"
    }
    columns {
      name = "uprn"
      type = "string"
    }
    columns {
      name = "street"
      type = "string"
    }
    columns {
      name = "locality"
      type = "string"
    }
    columns {
      name = "address3"
      type = "string"
    }
    columns {
      name = "town"
      type = "string"
    }
    columns {
      name = "county"
      type = "string"
    }
    columns {
      name = "postcode"
      type = "string"
    }
    columns {
      name = "easting"
      type = "int"
    }
    columns {
      name = "northing"
      type = "int"
    }
    columns {
      name = "lsoa_code"
      type = "string"
    }
    columns {
      name = "lsoa_name"
      type = "string"
    }
    columns {
      name = "msoa_code"
      type = "string"
    }
    columns {
      name = "msoa_name"
      type = "string"
    }
    columns {
      name = "district_code"
      type = "string"
    }
    columns {
      name = "district_name"
      type = "string"
    }
    columns {
      name = "ward_code"
      type = "string"
    }
    columns {
      name = "ward_name"
      type = "string"
    }
    columns {
      name = "parliamentary_constituency_code"
      type = "string"
    }
    columns {
      name = "parliamentary_constituency_name"
      type = "string"
    }
    columns {
      name = "region"
      type = "string"
    }
    columns {
      name = "urban_rural"
      type = "string"
    }
    columns {
      name = "type_of_resourced_provision"
      type = "string"
    }
    columns {
      name = "resourced_provision_on_roll"
      type = "int"
    }
    columns {
      name = "resourced_provision_capacity"
      type = "int"
    }
    columns {
      name = "sen_unit_on_roll"
      type = "int"
    }
    columns {
      name = "sen_unit_capacity"
      type = "int"
    }
    columns {
      name = "previous_la_code"
      type = "string"
    }
    columns {
      name = "previous_establishment_number"
      type = "string"
    }
    columns {
      name = "school_website"
      type = "string"
    }
    columns {
      name = "last_changed_date"
      type = "date"
    }
    columns {
      name = "snapshot"
      type = "string"
    }
  }
}
