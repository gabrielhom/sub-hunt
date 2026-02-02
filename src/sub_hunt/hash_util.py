import struct
import os

def calculate_hash(file_path: str):
    """
    Calculate OpenSubtitles moviehash.
    Algorithm: 64k at beginning + 64k at end + size of file
    """
    try:
        longlongformat = '<q'  # little-endian long long
        bytesize = struct.calcsize(longlongformat)
        
        with open(file_path, "rb") as f:
            filesize = os.path.getsize(file_path)
            hash = filesize
            
            if filesize < 65536 * 2:
                return None
            
            # Read first 64k
            for _ in range(65536 // bytesize):
                buffer = f.read(bytesize)
                (l_value,) = struct.unpack(longlongformat, buffer)
                hash += l_value
                hash = hash & 0xFFFFFFFFFFFFFFFF # to remain as 64bit integer
                
            # Read last 64k
            f.seek(max(0, filesize - 65536), 0)
            for _ in range(65536 // bytesize):
                buffer = f.read(bytesize)
                (l_value,) = struct.unpack(longlongformat, buffer)
                hash += l_value
                hash = hash & 0xFFFFFFFFFFFFFFFF
                
        return "{:016x}".format(hash)
    except IOError:
        return None
