"""Chip crypto checked against the worked example of ICAO Doc 9303 part 11 (appendix D)."""
import emrtd

H = bytes.fromhex


def test_keys_from_mrz():
    info = emrtd.mrz_information("L898902C", "690806", "940623")
    assert info == "L898902C<369080619406236"
    seed = emrtd.seed_from_mrz(info)
    assert seed == H("239AB9CB282DAF66231DC5A4DF6BFBAE")
    assert emrtd.kdf(seed, 1) == H("AB94FDECF2674FDFB9B391F85D7F76F2")
    assert emrtd.kdf(seed, 2) == H("7962D9ECE03D1ACD4C76089DCE131543")


def test_bac_and_secure_messaging():
    rnd_ic, rnd_ifd, k_ifd = H("4608F91988702212"), H("781723860C06C226"), H("0B795240CB7049B01C19B33E32804F0B")
    sent = []

    def chip(apdu):
        sent.append(apdu)
        if apdu[:2] == b"\x00\x84":
            return rnd_ic, 0x90, 0x00
        if apdu[:2] == b"\x00\x82":
            assert apdu[5:37] == H("72C29C2371CC9BDB65B779B8E8D37B29ECC154AA56A8799FAE2F498F76ED92F2")
            assert apdu[37:45] == H("5F1448EEA8AD90A7")
            return H("46B9342A41396CD7386BF5803104D7CEDC122B9132139BAF2EEDC94EE178534F2F2D235D074D7449"), 0x90, 0x00
        raise AssertionError(apdu.hex())

    s = emrtd.Session(chip)
    s.bac("L898902C<369080619406236", rnd_ifd=rnd_ifd, k_ifd=k_ifd)
    assert s.ks_enc == H("979EC13B1CBFE9DCD01AB0FED307EAE5")
    assert s.ks_mac == H("F1CB1F1FB5ADF208806B89DC579DC1F8")
    assert s.ssc == H("887022120C06C226")
    apdu = s.protect(0x00, 0xA4, 0x02, 0x0C, b"\x01\x1e")
    assert apdu == H("0CA4020C158709016375432908C044F68E08BF8B92D635FF24F800")


def test_dg1_parse():
    mrz = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<L898902C36UTO7408122F1204159ZE184226B<<<<<10"
    inner = b"\x5f\x1f" + bytes([88]) + mrz.encode()
    dg1 = b"\x61" + bytes([len(inner)]) + inner
    assert emrtd.parse_dg1(dg1) == mrz[:44] + "\n" + mrz[44:]


def test_secure_response_from_icao_example():
    s = emrtd.Session(lambda a: (b"", 0x90, 0x00))
    s.ks_enc, s.ks_mac = H("979EC13B1CBFE9DCD01AB0FED307EAE5"), H("F1CB1F1FB5ADF208806B89DC579DC1F8")
    s.ssc = H("887022120C06C227")
    data, sw1, sw2 = s.unprotect(H("990290008E08FA855A5D4C50A8ED"), 0x90, 0x00)
    assert (data, sw1, sw2) == (b"", 0x90, 0x00)
