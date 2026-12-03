"""Mock tests for regional percentile scaling."""

from unittest.mock import Mock, call, patch

import pytest

from eetools import utils
from eetools.constants import DEFAULT_MAX_PIXELS


def test_percentile_scale_builds_regional_scaling() -> None:
    image, region = Mock(), Mock()
    band = image.select.return_value
    stats = band.reduceRegion.return_value

    with patch.object(utils, "ee") as mock_ee:
        p_low, p_high = Mock(), Mock()
        mock_ee.Number.side_effect = [p_low, p_high]
        result = utils.percentile_scale(
            image, "b", 2.5, 97.5, region=region, scale=100, tile_scale=2
        )

    image.select.assert_called_once_with("b")
    mock_ee.Reducer.percentile.assert_called_once_with([2.5, 97.5], ["low", "high"])
    band.reduceRegion.assert_called_once_with(
        reducer=mock_ee.Reducer.percentile.return_value,
        geometry=region,
        scale=100,
        maxPixels=DEFAULT_MAX_PIXELS,
        tileScale=2,
    )
    assert stats.get.call_args_list == [call("b_low"), call("b_high")]
    stats.getInfo.assert_not_called()
    assert mock_ee.Number.call_args_list == [
        call(stats.get.return_value),
        call(stats.get.return_value),
    ]
    p_high.subtract.assert_called_once_with(p_low)
    band.subtract.assert_called_once_with(p_low)
    shifted = band.subtract.return_value
    shifted.divide.assert_called_once_with(p_high.subtract.return_value)
    scaled = shifted.divide.return_value
    scaled.clamp.assert_called_once_with(0, 1)
    clamped = scaled.clamp.return_value
    p_high.neq.assert_called_once_with(p_low)
    mock_ee.Image.constant.assert_called_once_with(p_high.neq.return_value)
    clamped.updateMask.assert_called_once_with(mock_ee.Image.constant.return_value)
    masked = clamped.updateMask.return_value
    masked.rename.assert_called_once_with("b")
    renamed = masked.rename.return_value
    renamed.copyProperties.assert_called_once_with(image, ["system:time_start"])
    mock_ee.Image.assert_called_once_with(renamed.copyProperties.return_value)
    assert result is mock_ee.Image.return_value


@pytest.mark.parametrize(("low", "high"), [(50, 10), (10, 10), (-1, 90), (10, 101)])
def test_percentile_scale_rejects_invalid_percentiles(low: float, high: float) -> None:
    image = Mock()
    with patch.object(utils, "ee") as mock_ee, pytest.raises(ValueError):
        utils.percentile_scale(image, "b", low, high, region=Mock(), scale=100)

    assert image.mock_calls == []
    assert mock_ee.mock_calls == []
