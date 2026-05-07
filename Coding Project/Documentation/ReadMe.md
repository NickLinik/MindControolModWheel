# Midi Mind Control Project


## What I did. 
I created A headset that controlls midi values based on brain wave data

## How I did It (And problems I faced)



### 1: Change Tactics
So first of all, initially I had a one week deadline to get the project approved, so I looked for a quick way to just get signal, and was able to do so over bluetooth using think gear connect and a quick python script based off the documentation. I was able to get data, however I was already running into intermittent connection issues, and then after updating my laptop a couple days later I was totally unable to connect (just my luck), and while I could still connect with my Ipad and phone, that doesn't me much in this usecase. I tried quite a few things, but just couldn't get the laptop to connect anymore so I decided to change tactics, and physically connect to the device. <br>

### 2: Hardware Changes
I pretty much followed [ this ](https://www.instructables.com/How-to-hack-EEG-toys-with-arduino/) guide for the initial hardware modifications. While my headset isnt exactly the same as the one in the guide (Gen 1 vs Gen 2),  it appears that the eeg chip itself, is either the same or similar in both versions, so it was fairly easy to do. Unfortunately it seems that my version of the headset isn't compatible with the library they were using in this guide, so I wont't have that tool to rely on. 


### 3: Proof of concept
Since at this point it was stil not 100% certian that this would actually work, I decided to make a quick and messy proof of concept script to make sure that this idea, and my hardware mods were actially viable. After reading through the [neurosky docs](https://developer.neurosky.com/docs/doku.php?id=thinkgear_communications_protocol), which make it clear that writing my own parser would be both necissary (To ensure I was getting accurate data and not just junk) and very tedious and time consuming to do. In order to not waste more time on a possible dead end I decided to give using an LLM a try, even though this is generally not the type of task it excells at and to my absolute suprise it actually did extremely well and resulted in this code in the first iteration. 
```
#include <Arduino.h>

static const uint32_t PC_BAUD = 115200;
static const uint32_t FT2_BAUD = 9600;

enum ParseState {
  WAIT_SYNC_1,
  WAIT_SYNC_2,
  WAIT_PAYLOAD_LEN,
  WAIT_PAYLOAD,
  WAIT_CHECKSUM
};

ParseState state = WAIT_SYNC_1;

uint8_t payload[170];
uint8_t payloadLen = 0;
uint8_t payloadIndex = 0;
uint8_t checksumAccumulator = 0;

int poorSignal = -1;
int attention = -1;
int meditation = -1;

int16_t rawWave = 0;

uint32_t deltaPower = 0;
uint32_t thetaPower = 0;
uint32_t lowAlphaPower = 0;
uint32_t highAlphaPower = 0;
uint32_t lowBetaPower = 0;
uint32_t highBetaPower = 0;
uint32_t lowGammaPower = 0;
uint32_t midGammaPower = 0;

unsigned long lastPrintMs = 0;
static const unsigned long PRINT_INTERVAL_MS = 100;

uint32_t read24BitBigEndian(const uint8_t* p) {
  return ((uint32_t)p[0] << 16) | ((uint32_t)p[1] << 8) | (uint32_t)p[2];
}

void processPayload(const uint8_t* data, uint8_t len) {
  uint8_t i = 0;

  while (i < len) {
    uint8_t code = data[i++];

    while (code == 0x55 && i < len) {
      code = data[i++];
    }

    switch (code) {
      case 0x02:  // poor signal
        if (i < len) poorSignal = data[i++];
        break;

      case 0x04:  // attention
        if (i < len) attention = data[i++];
        break;

      case 0x05:  // meditation
        if (i < len) meditation = data[i++];
        break;

      case 0x80: { // raw wave
        if (i < len) {
          uint8_t vlen = data[i++];
          if (vlen == 2 && i + 1 < len) {
            rawWave = (int16_t)((data[i] << 8) | data[i + 1]);
          }
          i += vlen;
          if (i > len) i = len;
        }
        break;
      }

      case 0x83: { // EEG power
        if (i < len) {
          uint8_t vlen = data[i++];
          if (vlen == 24 && i + 24 <= len) {
            deltaPower     = read24BitBigEndian(&data[i + 0]);
            thetaPower     = read24BitBigEndian(&data[i + 3]);
            lowAlphaPower  = read24BitBigEndian(&data[i + 6]);
            highAlphaPower = read24BitBigEndian(&data[i + 9]);
            lowBetaPower   = read24BitBigEndian(&data[i + 12]);
            highBetaPower  = read24BitBigEndian(&data[i + 15]);
            lowGammaPower  = read24BitBigEndian(&data[i + 18]);
            midGammaPower  = read24BitBigEndian(&data[i + 21]);
          }
          i += vlen;
          if (i > len) i = len;
        }
        break;
      }

      default:
        if (code < 0x80) {
          if (i < len) i += 1;
        } else {
          if (i < len) {
            uint8_t vlen = data[i++];
            i += vlen;
            if (i > len) i = len;
          }
        }
        break;
    }
  }
}

void parseByte(uint8_t b) {
  switch (state) {
    case WAIT_SYNC_1:
      if (b == 0xAA) state = WAIT_SYNC_2;
      break;

    case WAIT_SYNC_2:
      if (b == 0xAA) state = WAIT_PAYLOAD_LEN;
      else state = WAIT_SYNC_1;
      break;

    case WAIT_PAYLOAD_LEN:
      if (b > 169) {
        state = WAIT_SYNC_1;
      } else {
        payloadLen = b;
        payloadIndex = 0;
        checksumAccumulator = 0;
        state = (payloadLen == 0) ? WAIT_CHECKSUM : WAIT_PAYLOAD;
      }
      break;

    case WAIT_PAYLOAD:
      payload[payloadIndex++] = b;
      checksumAccumulator += b;
      if (payloadIndex >= payloadLen) state = WAIT_CHECKSUM;
      break;

    case WAIT_CHECKSUM: {
      uint8_t computed = ~checksumAccumulator;
      if (computed == b) {
        processPayload(payload, payloadLen);
      }
      state = WAIT_SYNC_1;
      break;
    }
  }
}

void printHeader() {
  Serial.println("poorSignal,attention,meditation,rawWave,delta,theta,lowAlpha,highAlpha,lowBeta,highBeta,lowGamma,midGamma");
}

void printRow() {
  Serial.print(poorSignal); Serial.print(",");
  Serial.print(attention); Serial.print(",");
  Serial.print(meditation); Serial.print(",");
  Serial.print(rawWave); Serial.print(",");
  Serial.print(deltaPower); Serial.print(",");
  Serial.print(thetaPower); Serial.print(",");
  Serial.print(lowAlphaPower); Serial.print(",");
  Serial.print(highAlphaPower); Serial.print(",");
  Serial.print(lowBetaPower); Serial.print(",");
  Serial.print(highBetaPower); Serial.print(",");
  Serial.print(lowGammaPower); Serial.print(",");
  Serial.println(midGammaPower);
}

void setup() {
  Serial.begin(PC_BAUD);
  Serial1.begin(FT2_BAUD);
  delay(500);
  printHeader();
}

void loop() {
  while (Serial1.available()) {
    parseByte((uint8_t)Serial1.read());
  }

  unsigned long now = millis();
  if (now - lastPrintMs >= PRINT_INTERVAL_MS) {
    lastPrintMs = now;
    printRow();
  }
}
```

#### Documenting LLM Use
Here are the screenshots of my prompt and the output.

<img src="ImgAssets/ChatGPT1.png">
 (the rest of the middle script screenshots are in the IMG Assets file just in case and named `ChatGPT...` It seems redundant putting all of them here, as its exactly the same script as above save the Baud Rates.)
<img src="ImgAssets/ChatGPT4.png">

What I learned from this interaction. as per the sylabus:

Most of the logic here is pretty self explanitory, and I've grown up around arduinos most of this was not new to me, however it definitely helped me brush up on my C++/Arduino syntax as I havent used either in a very long time. 

That being said there were some new things for one I learned about `enum` which lets you make a set of enumerated values or states you can use. In this case its used by the parser to determine what state of reading the think gear packet the program is in. [Source](https://www.w3schools.com/cpp/cpp_enum.asp) Additionally I had just learned about Big and little endian bytes after reading the neurosky doc and [googling it](https://betterexplained.com/articles/understanding-big-and-little-endian-byte-order/) and this implementation of parsing the 3 8bit eeg value bytes into one 24 bit byte is definately much more elegant than what I would have probably come up with.

#### Program Explanation
While incredibly tedious the program here is quite simple. The first 55 lines are pretty much just setting up the program, by declaring variables and their types. 

Next is `read24BitBigEndian() ` Which is a function that converts the 3 byte EEG Power Values that the headset sends, into usable numbers.

Next is the `processPayload()` function, which at the risk of oversimplifying does what it says it does  It iterates through the packet payload and processes and assigns the corresponding values to their appropriate variables. 

Finnaly there is `parseByte()` which is essentially the main parsing logic of the program. It too uses a switch case statement, and deciphers each part of a think gear packet by flipping through each listening state and processing accordingly. 

Next there are `printRow()` and `printHeader()` which again do exactly what they say they do, printing a row of data, and the header respectively. 

Next we get to the setup function which establishes both serial connections, waits, and then prints the header. 

Then finally we get the main loop, which while serial bytes are available, runs `parseByte()` on the incoming data, activating all the main logic described above. and then prints it every 100ms


At first the script didn't work, but after adjusting the Baud Rate and landing on `57600` as per [ this project ](https://github.com/JimRoskind/NeuroskyHacking/tree/master) from 2017 for the headset-board side communitation rate, and making sure the computer-arduino Baud rate was properly defined in my `platform.ini` file (By default it wasn't defined) It began to output credible data. 

(Correction: after adding the LLM screenshots to the file, and rereading them, I realize it clearly told me to check the `.ini` file however at the time I totally missed this)

For reference, this is what credible data looks like.
<img src="ImgAssets/CredibleData.png">

First signal quality, then attention and meditation, then the raw wave value, and then the eeg power values for each wavelength. 

While verifying that the values produced were in fact reasonable, and responed to thought, I then ran into the issue of the headset automatically shutting off after a few minutes as it wasn't connected to bluetooth. This was remidied by just simply pairing my phone to the device, and while this is definately not as streamlined as I may have wanted, I haven't found a better solution and this works fine. 

### 4: Build the main program

#### Considerations

Now that the concept is more or less proven, and the basic parser works its time to actually build the program. 

Now first I honestly expected to to modify the parser more or switch to a modified version of the one used in the project mentioned above, however after examining the options sticking with this really seems like the best choice. Right now it works fine and theres not a ton I can do to improve it (that would be worth the time investment). Additionally while the script I found online is definitely a little more comprehensive, I don't actually need any of that extra functionality, and the extra complexity and the large amount of modification I would need to do to get it to work for my purposes doesn't seem worth it. 

I also considered moving the parsing logic to my main python file, however just re writing the logic in python, only for it to do the same thing, but technically slower doesn't make a lot of sense. To be honest the only reason I considered this is because I find working with python much more enjoyable, but that is a spectacularly bad reason which doesn't justify the time cost. Especially for something that wasn't really in the scope of the project initially. 

Additionally I also do like that the low level parsing is handled separately as it makes the main python file a little more readable and takes advantage of the processing on the arduino, rather than doing it on the computer. A small optimization technicaly its there.

Now we are finally back to where we would be if bluetooth had worked. 

#### Planning

When I start a project like this I like to break it down into smaller tasks and to do that I generally do it visually with a diagram explaining the basic flow of the program. It looks stupid, but it works for me, so thats my planning phase.

<img src="ImgAssets/Stupid Program.png">


#### The Result
```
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


# Serial Setup Functions. Searches and connects.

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


#Gets values from the buffer, filters for good data.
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
               

```

This is probably the least spagetti thing i have ever made in a non professional context. 

Since im running short on time I will keep this consise. If there are any questions dont hesitate to emaial me. if you read my last paragraph you can tell I'm also pretty sleep deprived so ill do my best to be coherent too.

First we have the serial functions set which are responsivble for connecting the serial connection. I used pySerial for this as it seems like the best documented and simplest solution
` serialSearch() ` Irerates through devices and finds the UNO, Literally, and then returns that. This function is passed to serialSetup() Which establishes the serial connection.

Then theres serial read which once again is self explanitory. 

Then you have the parsing function which seperates the values and then puts them in my dataset. 

This dataset is then appended to the deque I called buffer. I'm saving all values because I was much more ambitious at this time in the project.

Next is the value retrival function wnich gets the individual values from buffer and also filters for poor signal. 

This is honestly really stupid looking and there has to be a better way to do this than reversing the buffer, looping it into values, and then reversing values to get the data back in left to right format

then theres `moving average' (not used) and `rsi()` which are self explanatory. they just do math

then theres a midi map function which just conforms values to midis 127-0 format.

Then get signals actually calls these functions does the computations and saves them in a dictionary which is easily accessable.

After testing I used RSI which seemed to be the best balance of noise filtering and spike detection

Next are the midi functions which take that value and the mirror the serial functions exept using mido to send midi.
Once again I chose this because It was well documented and easy to understand

then i string everything together at the end and call everything accordingly. I also added a terminal print readout of values for debugging. 

the problems i faced in this section were mainly just bad math, and trying to keep all the variables straight in my head, but ultimately that didnt happen too much

I used a lot of sources for this so here are [most](https://arc.net/folder/158BD60E-D412-4260-B94D-621856DCD6FA) of them





## Borrowed code

I borrowed no code, unless you count reading documentation, in which case I borrowed all the code


               



















