resource "aws_glue_catalog_table" "ons_population_estimates_syoa" {
  database_name = "incoming"
  name          = "ons_population_estimates_syoa"
  description   = "ONS mid-year population estimates by single year of age and sex, England and Wales, mid-2011 onwards, as published: LSOA and MSOA (2021 boundaries, ONS supporting information) and local authority (Nomis NM_2002_1). One row per area and mid-year (total, f0..f90, m0..m90; 90 = 90 and over), partitioned by edition"

  table_type = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL              = "TRUE"
    "classification"      = "parquet"
    "parquet.compression" = "SNAPPY"
  }

  storage_descriptor {
    location      = "s3://dantelore.data.incoming/ons_population_estimates_syoa/"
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
      name = "source"
      type = "string"
    }
    columns {
      name = "source_file"
      type = "string"
    }
    columns {
      name = "sheet"
      type = "string"
    }
    columns {
      name = "source_row"
      type = "int"
    }
    columns {
      name = "published"
      type = "string"
    }
    columns {
      name = "mid_year"
      type = "int"
    }
    columns {
      name = "area_type"
      type = "string"
    }
    columns {
      name = "area_code"
      type = "string"
    }
    columns {
      name = "area_name"
      type = "string"
    }
    columns {
      name = "lad_code"
      type = "string"
    }
    columns {
      name = "lad_vintage"
      type = "string"
    }
    columns {
      name = "lad_2023_code"
      type = "string"
    }
    columns {
      name = "lad_name"
      type = "string"
    }
    columns {
      name = "total"
      type = "int"
    }
    columns {
      name = "f0"
      type = "int"
    }
    columns {
      name = "f1"
      type = "int"
    }
    columns {
      name = "f2"
      type = "int"
    }
    columns {
      name = "f3"
      type = "int"
    }
    columns {
      name = "f4"
      type = "int"
    }
    columns {
      name = "f5"
      type = "int"
    }
    columns {
      name = "f6"
      type = "int"
    }
    columns {
      name = "f7"
      type = "int"
    }
    columns {
      name = "f8"
      type = "int"
    }
    columns {
      name = "f9"
      type = "int"
    }
    columns {
      name = "f10"
      type = "int"
    }
    columns {
      name = "f11"
      type = "int"
    }
    columns {
      name = "f12"
      type = "int"
    }
    columns {
      name = "f13"
      type = "int"
    }
    columns {
      name = "f14"
      type = "int"
    }
    columns {
      name = "f15"
      type = "int"
    }
    columns {
      name = "f16"
      type = "int"
    }
    columns {
      name = "f17"
      type = "int"
    }
    columns {
      name = "f18"
      type = "int"
    }
    columns {
      name = "f19"
      type = "int"
    }
    columns {
      name = "f20"
      type = "int"
    }
    columns {
      name = "f21"
      type = "int"
    }
    columns {
      name = "f22"
      type = "int"
    }
    columns {
      name = "f23"
      type = "int"
    }
    columns {
      name = "f24"
      type = "int"
    }
    columns {
      name = "f25"
      type = "int"
    }
    columns {
      name = "f26"
      type = "int"
    }
    columns {
      name = "f27"
      type = "int"
    }
    columns {
      name = "f28"
      type = "int"
    }
    columns {
      name = "f29"
      type = "int"
    }
    columns {
      name = "f30"
      type = "int"
    }
    columns {
      name = "f31"
      type = "int"
    }
    columns {
      name = "f32"
      type = "int"
    }
    columns {
      name = "f33"
      type = "int"
    }
    columns {
      name = "f34"
      type = "int"
    }
    columns {
      name = "f35"
      type = "int"
    }
    columns {
      name = "f36"
      type = "int"
    }
    columns {
      name = "f37"
      type = "int"
    }
    columns {
      name = "f38"
      type = "int"
    }
    columns {
      name = "f39"
      type = "int"
    }
    columns {
      name = "f40"
      type = "int"
    }
    columns {
      name = "f41"
      type = "int"
    }
    columns {
      name = "f42"
      type = "int"
    }
    columns {
      name = "f43"
      type = "int"
    }
    columns {
      name = "f44"
      type = "int"
    }
    columns {
      name = "f45"
      type = "int"
    }
    columns {
      name = "f46"
      type = "int"
    }
    columns {
      name = "f47"
      type = "int"
    }
    columns {
      name = "f48"
      type = "int"
    }
    columns {
      name = "f49"
      type = "int"
    }
    columns {
      name = "f50"
      type = "int"
    }
    columns {
      name = "f51"
      type = "int"
    }
    columns {
      name = "f52"
      type = "int"
    }
    columns {
      name = "f53"
      type = "int"
    }
    columns {
      name = "f54"
      type = "int"
    }
    columns {
      name = "f55"
      type = "int"
    }
    columns {
      name = "f56"
      type = "int"
    }
    columns {
      name = "f57"
      type = "int"
    }
    columns {
      name = "f58"
      type = "int"
    }
    columns {
      name = "f59"
      type = "int"
    }
    columns {
      name = "f60"
      type = "int"
    }
    columns {
      name = "f61"
      type = "int"
    }
    columns {
      name = "f62"
      type = "int"
    }
    columns {
      name = "f63"
      type = "int"
    }
    columns {
      name = "f64"
      type = "int"
    }
    columns {
      name = "f65"
      type = "int"
    }
    columns {
      name = "f66"
      type = "int"
    }
    columns {
      name = "f67"
      type = "int"
    }
    columns {
      name = "f68"
      type = "int"
    }
    columns {
      name = "f69"
      type = "int"
    }
    columns {
      name = "f70"
      type = "int"
    }
    columns {
      name = "f71"
      type = "int"
    }
    columns {
      name = "f72"
      type = "int"
    }
    columns {
      name = "f73"
      type = "int"
    }
    columns {
      name = "f74"
      type = "int"
    }
    columns {
      name = "f75"
      type = "int"
    }
    columns {
      name = "f76"
      type = "int"
    }
    columns {
      name = "f77"
      type = "int"
    }
    columns {
      name = "f78"
      type = "int"
    }
    columns {
      name = "f79"
      type = "int"
    }
    columns {
      name = "f80"
      type = "int"
    }
    columns {
      name = "f81"
      type = "int"
    }
    columns {
      name = "f82"
      type = "int"
    }
    columns {
      name = "f83"
      type = "int"
    }
    columns {
      name = "f84"
      type = "int"
    }
    columns {
      name = "f85"
      type = "int"
    }
    columns {
      name = "f86"
      type = "int"
    }
    columns {
      name = "f87"
      type = "int"
    }
    columns {
      name = "f88"
      type = "int"
    }
    columns {
      name = "f89"
      type = "int"
    }
    columns {
      name = "f90"
      type = "int"
    }
    columns {
      name = "m0"
      type = "int"
    }
    columns {
      name = "m1"
      type = "int"
    }
    columns {
      name = "m2"
      type = "int"
    }
    columns {
      name = "m3"
      type = "int"
    }
    columns {
      name = "m4"
      type = "int"
    }
    columns {
      name = "m5"
      type = "int"
    }
    columns {
      name = "m6"
      type = "int"
    }
    columns {
      name = "m7"
      type = "int"
    }
    columns {
      name = "m8"
      type = "int"
    }
    columns {
      name = "m9"
      type = "int"
    }
    columns {
      name = "m10"
      type = "int"
    }
    columns {
      name = "m11"
      type = "int"
    }
    columns {
      name = "m12"
      type = "int"
    }
    columns {
      name = "m13"
      type = "int"
    }
    columns {
      name = "m14"
      type = "int"
    }
    columns {
      name = "m15"
      type = "int"
    }
    columns {
      name = "m16"
      type = "int"
    }
    columns {
      name = "m17"
      type = "int"
    }
    columns {
      name = "m18"
      type = "int"
    }
    columns {
      name = "m19"
      type = "int"
    }
    columns {
      name = "m20"
      type = "int"
    }
    columns {
      name = "m21"
      type = "int"
    }
    columns {
      name = "m22"
      type = "int"
    }
    columns {
      name = "m23"
      type = "int"
    }
    columns {
      name = "m24"
      type = "int"
    }
    columns {
      name = "m25"
      type = "int"
    }
    columns {
      name = "m26"
      type = "int"
    }
    columns {
      name = "m27"
      type = "int"
    }
    columns {
      name = "m28"
      type = "int"
    }
    columns {
      name = "m29"
      type = "int"
    }
    columns {
      name = "m30"
      type = "int"
    }
    columns {
      name = "m31"
      type = "int"
    }
    columns {
      name = "m32"
      type = "int"
    }
    columns {
      name = "m33"
      type = "int"
    }
    columns {
      name = "m34"
      type = "int"
    }
    columns {
      name = "m35"
      type = "int"
    }
    columns {
      name = "m36"
      type = "int"
    }
    columns {
      name = "m37"
      type = "int"
    }
    columns {
      name = "m38"
      type = "int"
    }
    columns {
      name = "m39"
      type = "int"
    }
    columns {
      name = "m40"
      type = "int"
    }
    columns {
      name = "m41"
      type = "int"
    }
    columns {
      name = "m42"
      type = "int"
    }
    columns {
      name = "m43"
      type = "int"
    }
    columns {
      name = "m44"
      type = "int"
    }
    columns {
      name = "m45"
      type = "int"
    }
    columns {
      name = "m46"
      type = "int"
    }
    columns {
      name = "m47"
      type = "int"
    }
    columns {
      name = "m48"
      type = "int"
    }
    columns {
      name = "m49"
      type = "int"
    }
    columns {
      name = "m50"
      type = "int"
    }
    columns {
      name = "m51"
      type = "int"
    }
    columns {
      name = "m52"
      type = "int"
    }
    columns {
      name = "m53"
      type = "int"
    }
    columns {
      name = "m54"
      type = "int"
    }
    columns {
      name = "m55"
      type = "int"
    }
    columns {
      name = "m56"
      type = "int"
    }
    columns {
      name = "m57"
      type = "int"
    }
    columns {
      name = "m58"
      type = "int"
    }
    columns {
      name = "m59"
      type = "int"
    }
    columns {
      name = "m60"
      type = "int"
    }
    columns {
      name = "m61"
      type = "int"
    }
    columns {
      name = "m62"
      type = "int"
    }
    columns {
      name = "m63"
      type = "int"
    }
    columns {
      name = "m64"
      type = "int"
    }
    columns {
      name = "m65"
      type = "int"
    }
    columns {
      name = "m66"
      type = "int"
    }
    columns {
      name = "m67"
      type = "int"
    }
    columns {
      name = "m68"
      type = "int"
    }
    columns {
      name = "m69"
      type = "int"
    }
    columns {
      name = "m70"
      type = "int"
    }
    columns {
      name = "m71"
      type = "int"
    }
    columns {
      name = "m72"
      type = "int"
    }
    columns {
      name = "m73"
      type = "int"
    }
    columns {
      name = "m74"
      type = "int"
    }
    columns {
      name = "m75"
      type = "int"
    }
    columns {
      name = "m76"
      type = "int"
    }
    columns {
      name = "m77"
      type = "int"
    }
    columns {
      name = "m78"
      type = "int"
    }
    columns {
      name = "m79"
      type = "int"
    }
    columns {
      name = "m80"
      type = "int"
    }
    columns {
      name = "m81"
      type = "int"
    }
    columns {
      name = "m82"
      type = "int"
    }
    columns {
      name = "m83"
      type = "int"
    }
    columns {
      name = "m84"
      type = "int"
    }
    columns {
      name = "m85"
      type = "int"
    }
    columns {
      name = "m86"
      type = "int"
    }
    columns {
      name = "m87"
      type = "int"
    }
    columns {
      name = "m88"
      type = "int"
    }
    columns {
      name = "m89"
      type = "int"
    }
    columns {
      name = "m90"
      type = "int"
    }
  }

  partition_keys {
    name = "edition"
    type = "string"
  }
}
