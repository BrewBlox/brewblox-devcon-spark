import pytest

from brewblox_devcon_spark.models import (
    CROSS_PLATFORM_RESET_REASON_DATE,
    HandshakeMessage,
    parse_reset_reason,
)

BEFORE = '2026-07-06'
CUTOFF = CROSS_PLATFORM_RESET_REASON_DATE.isoformat()


@pytest.mark.parametrize(
    'firmware_date,reset_reason_hex,expected',
    [
        # Particle firmware: native codes
        (BEFORE, '00', 'NONE'),
        (BEFORE, '14', 'PIN_RESET'),
        (BEFORE, '0A', 'UNKNOWN'),
        # Cross-platform firmware, from the cutoff date itself
        (CUTOFF, '00', 'UNKNOWN'),
        (CUTOFF, '01', 'POWER_ON'),
        (CUTOFF, '16', 'USER_REQUESTED'),
        # The firmware sends lowercase hex
        (CUTOFF, '0a', 'SDIO'),
        # Same value, different meaning: the date resolves the overlap
        (BEFORE, '0a', 'UNKNOWN'),
        # Unknown values never fail the handshake
        (BEFORE, '01', 'UNKNOWN'),
        (CUTOFF, 'ff', 'UNKNOWN'),
        (CUTOFF, 'zz', 'UNKNOWN'),
        # A date old firmware could not have produced is treated as current
        ('not-a-date', '01', 'POWER_ON'),
    ],
)
def test_parse_reset_reason(firmware_date: str, reset_reason_hex: str, expected: str):
    assert parse_reset_reason(firmware_date, reset_reason_hex) == expected


def handshake(firmware_date: str, reset_reason_hex: str, reset_data_hex: str = '00') -> HandshakeMessage:
    return HandshakeMessage(
        name='BREWBLOX',
        firmware_version='ba1913ef',
        proto_version='845a4c25',
        firmware_date=firmware_date,
        proto_date=firmware_date,
        system_version='5.5.0',
        platform='esp32',
        reset_reason_hex=reset_reason_hex,
        reset_data_hex=reset_data_hex,
        device_id='a8032af2fda0',
    )


def test_handshake_reset_reason_by_firmware_date():
    assert handshake(BEFORE, '78').reset_reason == 'DFU_MODE'
    assert handshake(CUTOFF, '01').reset_reason == 'POWER_ON'
    assert handshake(CUTOFF, '01').reset_data == 'NOT_SPECIFIED'


def test_handshake_never_fails_on_reset_reason():
    # The old parser raised here, and the handshake was dropped
    assert handshake(CUTOFF, 'ff').reset_reason == 'UNKNOWN'


@pytest.mark.parametrize(
    'reset_reason_hex,reset_data_hex,expected',
    [
        # As a Spark 4 reports them since firmware bbfc82ac, in lowercase hex
        ('16', '02', ('USER_REQUESTED', 'CBOX_RESET')),
        ('13', '03', ('FACTORY_RESET', 'CBOX_FACTORY_RESET')),
        ('16', '09', ('USER_REQUESTED', 'PROVISIONING_REQUESTED')),
        ('16', '0a', ('USER_REQUESTED', 'PROVISIONING_DONE')),
        ('16', '0b', ('USER_REQUESTED', 'PROVISIONING_FAILED')),
        ('17', '02', ('FIRMWARE_UPDATE_ABORTED', 'CBOX_RESET')),
        # A panic's data is Device OS's panic code on a Spark 2 or 3, given as it came
        ('04', '0a', ('PANIC', '0a')),
        # A Spark 4's panic gives no data
        ('04', '00', ('PANIC', 'NOT_SPECIFIED')),
        # Data without a name never fails the handshake: 0x80 and up is the application's
        ('03', '80', ('SOFTWARE', '80')),
        ('03', 'zz', ('SOFTWARE', 'zz')),
    ],
)
def test_handshake_reset_data(reset_reason_hex: str, reset_data_hex: str, expected: tuple[str, str]):
    message = handshake(CUTOFF, reset_reason_hex, reset_data_hex)
    assert (message.reset_reason, message.reset_data) == expected


def test_handshake_panic_data_before_cutoff():
    # Firmware before the cutoff gives Particle's own reason codes, which name the panic as well
    message = handshake(BEFORE, '82', '01')
    assert (message.reset_reason, message.reset_data) == ('PANIC', '01')
