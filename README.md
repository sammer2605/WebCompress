# WebCompress Tool
This tool is intended to eventually crop, compress, and optimize all image assets across our sites. 

## Libraries
This tool relies on the pyvips library and the underlying C library, vips. 
```brew install vips```
```pip install pyvips```
You will also find fastapi and uvicorn to be necessary libraries in this tool.
```pip install fastapi uvicorn python-multipart```