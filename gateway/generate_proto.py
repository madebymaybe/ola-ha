from pathlib import Path
from grpc_tools import protoc
import grpc_tools

root = Path(__file__).parent
proto = root / "proto" / "wifican.proto"
include = Path(grpc_tools.__file__).parent / "_proto"
result = protoc.main([
    "grpc_tools.protoc",
    f"-I{proto.parent}",
    f"-I{include}",
    f"--python_out={root / 'ola_gateway'}",
    f"--grpc_python_out={root / 'ola_gateway'}",
    str(proto),
])
if result:
    raise SystemExit(result)

# grpcio-tools emits an absolute sibling import. Since the generated files
# live inside ola_gateway, make it package-relative.
grpc_file = root / "ola_gateway" / "wifican_pb2_grpc.py"
text = grpc_file.read_text(encoding="utf-8")
grpc_file.write_text(text.replace("import wifican_pb2", "from . import wifican_pb2"), encoding="utf-8")
