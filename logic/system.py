import psutil as pc

def cpu_usage():
    return pc.cpu_percent(interval=None)

def ram_usage():
    mem = pc.virtual_memory() 
    return round(mem.used / (1024**3) , 1)
