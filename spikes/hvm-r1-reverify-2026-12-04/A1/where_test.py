import hvm, hvm.core.resolve, hvm.core.shimgen
def test_where():
    print("HVM_FILE", hvm.__file__)
    print("TEMPLATE", hvm.core.shimgen._TEMPLATE)
