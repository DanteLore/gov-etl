resource "aws_glue_catalog_table" "ons_output_area_lookup_2021" {
  name          = "ons_output_area_lookup_2021"
  database_name = "incoming"
  table_type    = "EXTERNAL_TABLE"
  description   = "ONS lookups from 2021 Census output areas to LSOAs, MSOAs, 2022 wards and local authorities, and 2024 built-up areas (towns), England and Wales"

  parameters = {
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/ons_output_area_lookup_2021/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
      parameters = {
        "serialization.format" = "1"
      }
    }

    columns {
      name = "oa21cd"
      type = "string"
    }
    columns {
      name = "lsoa21cd"
      type = "string"
    }
    columns {
      name = "lsoa21nm"
      type = "string"
    }
    columns {
      name = "msoa21cd"
      type = "string"
    }
    columns {
      name = "msoa21nm"
      type = "string"
    }
    columns {
      name = "wd22cd"
      type = "string"
    }
    columns {
      name = "wd22nm"
      type = "string"
    }
    columns {
      name = "lad22cd"
      type = "string"
    }
    columns {
      name = "lad22nm"
      type = "string"
    }
    columns {
      name = "rgn22cd"
      type = "string"
    }
    columns {
      name = "rgn22nm"
      type = "string"
    }
    columns {
      name = "bua24cd"
      type = "string"
    }
    columns {
      name = "bua24nm"
      type = "string"
    }
  }
}
