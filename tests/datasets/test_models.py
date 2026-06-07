import pytest
from idx_alpha.datasets.models import DatasetSpec

def test_dataset_spec_hashing():
    spec1 = DatasetSpec(
        provider_id="POLY",
        universe=["MSFT", "AAPL"],
        start_date="2020-01-01",
        end_date="2020-12-31",
        resolution="1D",
        adjustment_methodology="SPLIT_ONLY",
        schema_version="v1",
        builder_version="v1.0",
        snapshot_id="snap1"
    )

    spec2 = DatasetSpec(
        provider_id="poly",
        universe=["AAPL", "MSFT"],
        start_date="2020-01-01",
        end_date="2020-12-31",
        resolution="1d",
        adjustment_methodology="split_only",
        schema_version="v1",
        builder_version="v1.0",
        snapshot_id="snap1"
    )

    assert spec1.get_spec_hash() == spec2.get_spec_hash()

def test_dataset_spec_checksum_ignored():
    spec1 = DatasetSpec(
        provider_id="poly", universe=["aapl"], start_date="2020", end_date="2021",
        resolution="1d", adjustment_methodology="none", schema_version="1", builder_version="1", snapshot_id="1", raw_data_checksum="AAA"
    )
    spec2 = DatasetSpec(
        provider_id="poly", universe=["aapl"], start_date="2020", end_date="2021",
        resolution="1d", adjustment_methodology="none", schema_version="1", builder_version="1", snapshot_id="1", raw_data_checksum="BBB"
    )
    assert spec1.get_spec_hash() == spec2.get_spec_hash()
