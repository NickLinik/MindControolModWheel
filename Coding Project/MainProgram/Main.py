from dataclasses import dataclass
import serial
import serial.tools.list_ports
from collections import deque
import mido



@dataclass
class EEGLine:
    poorSignal: int
    attention: int
    meditation: int
    rawWave: int
    delta: int
    theta: int
    lowAlpha: int
    highAlpha: int
    lowBeta: int
    highBeta: int
    lowGamma: int
    midGamma: int

#12
 
buffer=deque(maxlen=300) # serial connection outputs every 100ms, So 30 seconds of data.


# serial setup Functions. Searches and connects.

def SerialSearch():
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if "UNO" in port.description:
            Device = port.device
            print(f"Found device {port.description} on {Device}")
            return Device
    print("No device found")
    return None

        

def SerialSetup(Device):

    if Device is None:
        print("No device found, exiting")
        exit(1)
    
    else:
        try:
            ser = serial.Serial(port=Device, baudrate=115200, timeout=1)
            print("Serial connection established")
            return ser
        except :
            print("Failed to establish serial connection, exiting")
            exit(1)


def SerialRead(ser):
    line = ser.readline()
    return line.decode("utf-8")


#parses da lines 
def parseEEGLine(line: str):

    line = line.strip()

    SLine = line.split(",")



    if not line or len(SLine) != 12:
        return None
    
    try:
        int(SLine[0])

        Values = [int(x) for x in SLine]  # I just recently learned about comprehensions, and i cant decide if i hate it yet. 
        

        return EEGLine(*Values)
    except ValueError:
        return None

#print(parseEEGLine("0,0,0,0,0,0,0,0,0,0,0,0"))


#gets values from the buffer, filters for good data.
def getValues(buffer, value, n, maxPoorSignal):
    values = []
    for data in reversed(buffer):
        if data.poorSignal <= maxPoorSignal:
            values.append(getattr(data, value))

            if len(values) == n:
                break
    values.reverse() #there has to be a less stupid way to do this, but I cant think of it rn. fix later
    return values


# Actual Math Functions.

def movingAverage(values):
    if not values:
        return None
    return sum(values) / len(values)





def RSI(values):
    if len(values) < 2:
        return None
    gains = []
    losses = []
    for i in range(1, len(values)):
        change = values[i] - values[i - 1]
        if change > 0:
            gains.append(change)
        else:
            losses.append(-change)
    averageGain = sum(gains) / (len(values)-1) if gains else 0
    averageLoss = sum(losses) / (len(values)-1) if losses else 0

    if averageLoss == 0:
        return 100

    rs = averageGain / averageLoss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def midiMap(value, in_min, in_max,):
    if value is None:
        return None
    if value < in_min:
        value = in_min
    if value > in_max: 
        value = in_max
    return int((value - in_min) * (127) / (in_max - in_min))


    

def getSignals(buffer):
    attentionValues = getValues(buffer, "attention", 100, 55)
    meditationValues = getValues(buffer, "meditation", 100, 55)
    
    Signals = {
        "attention": {
            "raw": attentionValues[-1] if attentionValues else None,
            "ma": movingAverage(attentionValues) if attentionValues else None,
            "rsi": RSI(attentionValues) if attentionValues else None
        },
        "meditation": {
            "raw": meditationValues[-1] if meditationValues else None,
            "ma": movingAverage(meditationValues) if meditationValues else None,
            "rsi": RSI(meditationValues) if meditationValues else None
        }
    }
    return Signals


def findIACDriver():

    ports = mido.get_output_names()

    for port in ports:

        if "IAC" in port:

            print(f"Found IAC port: {port}")

            return port

    print("No IAC Driver port found")

    return None

def midiSetup(portName=None):
    try:
        if portName is None:
            midiPort = mido.open_output()
        else:
            midiPort = mido.open_output(portName)
        print(f"MIDI output established on {portName}")
        return midiPort
    except:
        print("Failed")
        exit(1)


def midiSend(midiPort, control, sendvalue,):
    if sendvalue is None:
        return
    if sendvalue < 0:
        sendvalue = 0
    if sendvalue > 127:
        sendvalue = 127

    
    msg = mido.Message('control_change', control=control, value=sendvalue,)
    midiPort.send(msg)









ser = SerialSetup(SerialSearch()) 

midiport = midiSetup(findIACDriver())
   



while True:
    line = SerialRead(ser)
    #print(line)
    EEGData = parseEEGLine(line)
    if EEGData is not None:
        if EEGData.attention < 0 or EEGData.meditation < 0:
            continue
        buffer.append(EEGData)

        SIGNAL= getSignals(buffer)

        control = SIGNAL["attention"]["rsi"]
        sendvalue = midiMap(control, 0, 100)


        midiSend(midiport, 1, sendvalue) 
        

        print (f"Attention RSI: {SIGNAL['attention']['rsi']}, MIDI Value: {sendvalue}")

        print ({SIGNAL['attention']['raw']})
               
               
