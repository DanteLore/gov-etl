resource "aws_glue_catalog_table" "dfe_school_applications_offers" {
  name          = "dfe_school_applications_offers"
  database_name = "incoming"
  table_type    = "EXTERNAL_TABLE"
  description   = "DfE primary and secondary school applications and offers, school level, England, admission years 2014 onwards; raw CSV as published, partitioned by release"

  # Raw CSV exactly as DfE publishes it, every column a string. The loader checks the header matches
  # these columns, in order, before uploading.
  parameters = {
    "classification"         = "csv"
    "skip.header.line.count" = "1"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_school_applications_offers/"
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
      name = "school_phase"
      type = "string"
    }
    columns {
      name = "school_laestab"
      type = "string"
    }
    columns {
      name = "no_of_preferences"
      type = "string"
    }
    columns {
      name = "no_of_preferences_99"
      type = "string"
    }
    columns {
      name = "school_name"
      type = "string"
    }
    columns {
      name = "total_number_places_offered"
      type = "string"
    }
    columns {
      name = "number_preferred_offers"
      type = "string"
    }
    columns {
      name = "number_1st_preference_offers"
      type = "string"
    }
    columns {
      name = "number_2nd_preference_offers"
      type = "string"
    }
    columns {
      name = "number_3rd_preference_offers"
      type = "string"
    }
    columns {
      name = "times_put_as_any_preferred_school"
      type = "string"
    }
    columns {
      name = "times_put_as_1st_preference"
      type = "string"
    }
    columns {
      name = "times_put_as_2nd_preference"
      type = "string"
    }
    columns {
      name = "times_put_as_3rd_preference"
      type = "string"
    }
    columns {
      name = "proportion_1stprefs_v_1stprefoffers"
      type = "string"
    }
    columns {
      name = "proportion_1stprefs_v_totaloffers"
      type = "string"
    }
    columns {
      name = "all_applications_from_another_la"
      type = "string"
    }
    columns {
      name = "offers_to_applicants_from_another_la"
      type = "string"
    }
    columns {
      name = "establishment_type"
      type = "string"
    }
    columns {
      name = "denomination"
      type = "string"
    }
    columns {
      name = "fsm_eligible_percent"
      type = "string"
    }
    columns {
      name = "admissions_policy"
      type = "string"
    }
    columns {
      name = "urban_rural"
      type = "string"
    }
    columns {
      name = "allthrough_school"
      type = "string"
    }
    columns {
      name = "parliamentaryconstituency_code"
      type = "string"
    }
    columns {
      name = "parliamentaryconstituency_name"
      type = "string"
    }
    columns {
      name = "school_urn"
      type = "string"
    }
    columns {
      name = "entry_year"
      type = "string"
    }
  }

  partition_keys {
    name = "release"
    type = "string"
  }
}
