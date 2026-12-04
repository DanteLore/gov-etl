resource "aws_glue_catalog_table" "gias_establishments" {
  database_name = "incoming"
  name          = "gias_establishments"
  description   = "DfE Get Information About Schools (GIAS): the full establishment extract (every establishment, open and closed), every column as published (strings, snake_case names; head teacher names left out), one snapshot per load. Partitioned by snapshot (yyyy-mm-dd)"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/gias_establishments/"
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
      name = "la_code"
      type = "string"
    }
    columns {
      name = "la_name"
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
      name = "type_of_establishment_code"
      type = "string"
    }
    columns {
      name = "type_of_establishment_name"
      type = "string"
    }
    columns {
      name = "establishment_type_group_code"
      type = "string"
    }
    columns {
      name = "establishment_type_group_name"
      type = "string"
    }
    columns {
      name = "establishment_status_code"
      type = "string"
    }
    columns {
      name = "establishment_status_name"
      type = "string"
    }
    columns {
      name = "reason_establishment_opened_code"
      type = "string"
    }
    columns {
      name = "reason_establishment_opened_name"
      type = "string"
    }
    columns {
      name = "open_date"
      type = "string"
    }
    columns {
      name = "reason_establishment_closed_code"
      type = "string"
    }
    columns {
      name = "reason_establishment_closed_name"
      type = "string"
    }
    columns {
      name = "close_date"
      type = "string"
    }
    columns {
      name = "phase_of_education_code"
      type = "string"
    }
    columns {
      name = "phase_of_education_name"
      type = "string"
    }
    columns {
      name = "statutory_low_age"
      type = "string"
    }
    columns {
      name = "statutory_high_age"
      type = "string"
    }
    columns {
      name = "boarders_code"
      type = "string"
    }
    columns {
      name = "boarders_name"
      type = "string"
    }
    columns {
      name = "nursery_provision_name"
      type = "string"
    }
    columns {
      name = "official_sixth_form_code"
      type = "string"
    }
    columns {
      name = "official_sixth_form_name"
      type = "string"
    }
    columns {
      name = "gender_code"
      type = "string"
    }
    columns {
      name = "gender_name"
      type = "string"
    }
    columns {
      name = "religious_character_code"
      type = "string"
    }
    columns {
      name = "religious_character_name"
      type = "string"
    }
    columns {
      name = "religious_ethos_name"
      type = "string"
    }
    columns {
      name = "diocese_code"
      type = "string"
    }
    columns {
      name = "diocese_name"
      type = "string"
    }
    columns {
      name = "admissions_policy_code"
      type = "string"
    }
    columns {
      name = "admissions_policy_name"
      type = "string"
    }
    columns {
      name = "school_capacity"
      type = "string"
    }
    columns {
      name = "special_classes_code"
      type = "string"
    }
    columns {
      name = "special_classes_name"
      type = "string"
    }
    columns {
      name = "census_date"
      type = "string"
    }
    columns {
      name = "number_of_pupils"
      type = "string"
    }
    columns {
      name = "number_of_boys"
      type = "string"
    }
    columns {
      name = "number_of_girls"
      type = "string"
    }
    columns {
      name = "percentage_fsm"
      type = "string"
    }
    columns {
      name = "trust_school_flag_code"
      type = "string"
    }
    columns {
      name = "trust_school_flag_name"
      type = "string"
    }
    columns {
      name = "trusts_code"
      type = "string"
    }
    columns {
      name = "trusts_name"
      type = "string"
    }
    columns {
      name = "school_sponsor_flag_name"
      type = "string"
    }
    columns {
      name = "school_sponsors_name"
      type = "string"
    }
    columns {
      name = "federation_flag_name"
      type = "string"
    }
    columns {
      name = "federations_code"
      type = "string"
    }
    columns {
      name = "federations_name"
      type = "string"
    }
    columns {
      name = "ukprn"
      type = "string"
    }
    columns {
      name = "fehe_identifier"
      type = "string"
    }
    columns {
      name = "further_education_type_name"
      type = "string"
    }
    columns {
      name = "last_changed_date"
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
      name = "county_name"
      type = "string"
    }
    columns {
      name = "postcode"
      type = "string"
    }
    columns {
      name = "school_website"
      type = "string"
    }
    columns {
      name = "telephone_num"
      type = "string"
    }
    columns {
      name = "head_preferred_job_title"
      type = "string"
    }
    columns {
      name = "bso_inspectorate_name_name"
      type = "string"
    }
    columns {
      name = "inspectorate_report"
      type = "string"
    }
    columns {
      name = "date_of_last_inspection_visit"
      type = "string"
    }
    columns {
      name = "next_inspection_visit"
      type = "string"
    }
    columns {
      name = "teen_moth_name"
      type = "string"
    }
    columns {
      name = "teen_moth_places"
      type = "string"
    }
    columns {
      name = "ccf_name"
      type = "string"
    }
    columns {
      name = "senpru_name"
      type = "string"
    }
    columns {
      name = "ebd_name"
      type = "string"
    }
    columns {
      name = "places_pru"
      type = "string"
    }
    columns {
      name = "ft_prov_name"
      type = "string"
    }
    columns {
      name = "ed_by_other_name"
      type = "string"
    }
    columns {
      name = "section41_approved_name"
      type = "string"
    }
    columns {
      name = "sen1_name"
      type = "string"
    }
    columns {
      name = "sen2_name"
      type = "string"
    }
    columns {
      name = "sen3_name"
      type = "string"
    }
    columns {
      name = "sen4_name"
      type = "string"
    }
    columns {
      name = "sen5_name"
      type = "string"
    }
    columns {
      name = "sen6_name"
      type = "string"
    }
    columns {
      name = "sen7_name"
      type = "string"
    }
    columns {
      name = "sen8_name"
      type = "string"
    }
    columns {
      name = "sen9_name"
      type = "string"
    }
    columns {
      name = "sen10_name"
      type = "string"
    }
    columns {
      name = "sen11_name"
      type = "string"
    }
    columns {
      name = "sen12_name"
      type = "string"
    }
    columns {
      name = "sen13_name"
      type = "string"
    }
    columns {
      name = "type_of_resourced_provision_name"
      type = "string"
    }
    columns {
      name = "resourced_provision_on_roll"
      type = "string"
    }
    columns {
      name = "resourced_provision_capacity"
      type = "string"
    }
    columns {
      name = "sen_unit_on_roll"
      type = "string"
    }
    columns {
      name = "sen_unit_capacity"
      type = "string"
    }
    columns {
      name = "gor_code"
      type = "string"
    }
    columns {
      name = "gor_name"
      type = "string"
    }
    columns {
      name = "district_administrative_code"
      type = "string"
    }
    columns {
      name = "district_administrative_name"
      type = "string"
    }
    columns {
      name = "administrative_ward_code"
      type = "string"
    }
    columns {
      name = "administrative_ward_name"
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
      name = "urban_rural_code"
      type = "string"
    }
    columns {
      name = "urban_rural_name"
      type = "string"
    }
    columns {
      name = "gssla_code_name"
      type = "string"
    }
    columns {
      name = "easting"
      type = "string"
    }
    columns {
      name = "northing"
      type = "string"
    }
    columns {
      name = "msoa_name"
      type = "string"
    }
    columns {
      name = "lsoa_name"
      type = "string"
    }
    columns {
      name = "inspectorate_name_name"
      type = "string"
    }
    columns {
      name = "sen_stat"
      type = "string"
    }
    columns {
      name = "sen_no_stat"
      type = "string"
    }
    columns {
      name = "boarding_establishment_name"
      type = "string"
    }
    columns {
      name = "props_name"
      type = "string"
    }
    columns {
      name = "previous_la_code"
      type = "string"
    }
    columns {
      name = "previous_la_name"
      type = "string"
    }
    columns {
      name = "previous_establishment_number"
      type = "string"
    }
    columns {
      name = "country_name"
      type = "string"
    }
    columns {
      name = "uprn"
      type = "string"
    }
    columns {
      name = "site_name"
      type = "string"
    }
    columns {
      name = "qab_name_code"
      type = "string"
    }
    columns {
      name = "qab_name_name"
      type = "string"
    }
    columns {
      name = "establishment_accredited_code"
      type = "string"
    }
    columns {
      name = "establishment_accredited_name"
      type = "string"
    }
    columns {
      name = "qab_report"
      type = "string"
    }
    columns {
      name = "ch_number"
      type = "string"
    }
    columns {
      name = "msoa_code"
      type = "string"
    }
    columns {
      name = "lsoa_code"
      type = "string"
    }
    columns {
      name = "fsm"
      type = "string"
    }
    columns {
      name = "accreditation_expiry_date"
      type = "string"
    }
    columns {
      name = "source_row"
      type = "int"
    }
  }

  partition_keys {
    name = "snapshot"
    type = "string"
  }
}
