resource "aws_glue_catalog_table" "dfe_applications_offers_la" {
  name          = "dfe_applications_offers_la"
  database_name = "incoming"
  table_type    = "EXTERNAL_TABLE"
  description   = "DfE primary and secondary school applications and offers by local authority of residence, with regional and national totals; raw CSV as published, partitioned by release"

  # Raw CSV exactly as DfE publishes it, every column a string. The loader checks the header matches
  # these columns, in order, before uploading.
  parameters = {
    "classification"         = "csv"
    "skip.header.line.count" = "1"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/dfe_applications_offers_la/"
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
      name = "new_la_code"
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
      name = "school_phase"
      type = "string"
    }
    columns {
      name = "nc_year_admission"
      type = "string"
    }
    columns {
      name = "admission_numbers"
      type = "string"
    }
    columns {
      name = "applications_received"
      type = "string"
    }
    columns {
      name = "online_applications"
      type = "string"
    }
    columns {
      name = "online_apps_percent"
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
      name = "first_preference_offers"
      type = "string"
    }
    columns {
      name = "first_preference_offers_percent"
      type = "string"
    }
    columns {
      name = "second_preference_offers"
      type = "string"
    }
    columns {
      name = "second_preference_offers_percent"
      type = "string"
    }
    columns {
      name = "third_preference_offers"
      type = "string"
    }
    columns {
      name = "third_preference_offers_percent"
      type = "string"
    }
    columns {
      name = "one_of_the_three_preference_offers"
      type = "string"
    }
    columns {
      name = "one_of_the_three_preference_offers_percent"
      type = "string"
    }
    columns {
      name = "preferred_school_offer"
      type = "string"
    }
    columns {
      name = "preferred_school_offer_percent"
      type = "string"
    }
    columns {
      name = "non_preferred_offer"
      type = "string"
    }
    columns {
      name = "non_preferred_offer_percent"
      type = "string"
    }
    columns {
      name = "no_offer"
      type = "string"
    }
    columns {
      name = "no_offer_percent"
      type = "string"
    }
    columns {
      name = "schools_in_la_offer"
      type = "string"
    }
    columns {
      name = "schools_in_la_offer_percent"
      type = "string"
    }
    columns {
      name = "schools_in_another_la_offer"
      type = "string"
    }
    columns {
      name = "schools_in_another_la_offer_percent"
      type = "string"
    }
    columns {
      name = "offers_to_nonapplicants"
      type = "string"
    }
  }

  partition_keys {
    name = "release"
    type = "string"
  }
}
