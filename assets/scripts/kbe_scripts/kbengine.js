var KBEngine = KBEngine || {};

/*-----------------------------------------------------------------------------------------
					    	JavaScript Inheritance
-----------------------------------------------------------------------------------------*/
/* Simple JavaScript Inheritance for ES 5.1
 * based on http://ejohn.org/blog/simple-javascript-inheritance/
 *  (inspired by base2 and Prototype)
 * MIT Licensed.
 */

// The base Class implementation (does nothing)
KBEngine.Class = function(){};
// Create a new Class that inherits from this class
KBEngine.Class.extend = function(props) {
	var _super = this.prototype;
    var fnTest = /xyz/.test(function(){xyz;}) ? /\b_super\b/ : /.*/;
	// Set up the prototype to inherit from the base class
	// (but without running the ctor constructor)
	var proto = Object.create(_super);

	// Copy the properties over onto the new prototype
	for (var name in props) {
		// Check if we're overwriting an existing function
		proto[name] = typeof props[name] === "function" &&
		typeof _super[name] == "function" && fnTest.test(props[name])
			? (function(name, fn){
				return function() {
					var tmp = this._super;

					// Add a new ._super() method that is the same method
					// but on the super-class
					this._super = _super[name];

					// The method only need to be bound temporarily, so we
					// remove it when we're done executing
					var ret = fn.apply(this, arguments);
					this._super = tmp;

					return ret;
				};
			})(name, props[name])
			: props[name];
	}

	// The new constructor
	var newClass = typeof proto.ctor === "function"
		? proto.hasOwnProperty("ctor")
			? proto.ctor // All construction is actually done in the ctor method
			: function SubClass(){ _super.ctor.apply(this, arguments); }
		: function EmptyClass(){};

	// Populate our constructed prototype object
	newClass.prototype = proto;

	// Enforce the constructor to be what we expect
	proto.constructor = newClass;

	// And make this class extendable
	newClass.extend = KBEngine.Class.extend;

	return newClass;
};

/*
	如果ArrayBuffer没有transfer()的方法, 则为ArrayBuffer添加transfer()方法
	该方法回一个新的ArrayBuffer， 其内容取自oldBuffer的数据，并且根据 newByteLength 的大小来对数据进行截取
	参考:https://developer.mozilla.org/zh-CN/docs/Web/JavaScript/Reference/Global_Objects/ArrayBuffer/transfer
 */
if(!ArrayBuffer.transfer) {
    ArrayBuffer.transfer = function (source, length) {
        source = Object(source);
		var dest = new ArrayBuffer(length);
		
        if(!(source instanceof ArrayBuffer) || !(dest instanceof ArrayBuffer)) {
            throw new TypeError("ArrayBuffer.transfer, error: Source and destination must be ArrayBuffer instances");
		}
		
        if(dest.byteLength >= source.byteLength) {
			var buf = new Uint8Array(dest);
			buf.set(new Uint8Array(source), 0);
		}
		else {
			throw new RangeError("ArrayBuffer.transfer, error: destination has not enough space");
		}
		
		return dest;
    };
};

// export
window.Class = KBEngine.Class;

/*-----------------------------------------------------------------------------------------
												global
-----------------------------------------------------------------------------------------*/
KBEngine.PACKET_MAX_SIZE		 = 150000;
KBEngine.PACKET_MAX_SIZE_TCP	 = 146000;
KBEngine.PACKET_MAX_SIZE_UDP	 = 147200;

KBEngine.MESSAGE_ID_LENGTH		 = 2;
KBEngine.MESSAGE_LENGTH_LENGTH	 = 2;
KBEngine.MESSAGE_LENGTH1_LENGTH  = 4;
KBEngine.MESSAGE_MAX_SIZE		 = 65535;

KBEngine.CLIENT_NO_FLOAT		 = 0;
KBEngine.KBE_FLT_MAX			 = 3.402823466e+38;

/*-----------------------------------------------------------------------------------------
												number64bits
-----------------------------------------------------------------------------------------*/
KBEngine.INT64 = function(lo, hi)
{
	this.lo = lo;
	this.hi = hi;
	
	this.sign = 1;
	
	if(hi >= 2147483648)
	{
		this.sign = -1;
		if(this.lo > 0)
		{
			this.lo = (4294967296 - this.lo) & 0xffffffff;
			this.hi = 4294967295 - this.hi;
		}
		else
		{
			this.lo = (4294967296 - this.lo) & 0xffffffff;
			this.hi = 4294967296 - this.hi;
		}
	}
	
	this.toString = function()
	{
		var result = "";
		
		if(this.sign < 0)
		{
			result += "-"
		}
		
		var low = this.lo.toString(16);
		var high = this.hi.toString(16);
		
		if(this.hi > 0)
		{
			result += high;
			for(var i = 8 - low.length; i > 0; --i)
			{
				result += "0";
			}
		}
		result += low;
		
		return result;
		
	}
}

KBEngine.UINT64 = function(lo, hi)
{
	this.lo = lo;
	this.hi = hi;
	
	this.toString = function()
	{
		var low = this.lo.toString(16);
		var high = this.hi.toString(16);
		
		var result = "";
		if(this.hi > 0)
		{
			result += high;
			for(var i = 8 - low.length; i > 0; --i)
			{
				result += "0";
			}
		}
		result += low;
		return result;
	}
}

/*-----------------------------------------------------------------------------------------
												debug
-----------------------------------------------------------------------------------------*/
KBEngine.INFO_MSG = function(s)
{
	console.info(s);
}

KBEngine.DEBUG_MSG = function(s)
{
	console.debug(s);
}

KBEngine.ERROR_MSG = function(s)
{
	console.error(s);
}

KBEngine.WARNING_MSG = function(s)
{
	console.warn(s);
}

/*-----------------------------------------------------------------------------------------
												string
-----------------------------------------------------------------------------------------*/
KBEngine.utf8ArrayToString = function(array)
{
    var out, i, len, c;
    var char2, char3;

    out = "";
    len = array.length;
    i = 0;

    while(i < len)
    {
        c = array[i++];

        switch(c >> 4)
        {
            case 0: case 1: case 2: case 3: case 4: case 5: case 6: case 7:
            // 0xxxxxxx
            out += String.fromCharCode(c);
            break;
            case 12: case 13:
            // 110x xxxx   10xx xxxx
            char2 = array[i++];
            out += String.fromCharCode(((c & 0x1F) << 6) | (char2 & 0x3F));
            break;
            case 14:
                // 1110 xxxx  10xx xxxx  10xx xxxx
                char2 = array[i++];
                char3 = array[i++];
                out += String.fromCharCode(((c & 0x0F) << 12) |
                    ((char2 & 0x3F) << 6) |
                    ((char3 & 0x3F) << 0));
                break;
        }
    }
    
    return out;
}

KBEngine.stringToUTF8Bytes = function(str) 
{
    var utf8 = [];
    for (var i=0; i < str.length; i++) {
        var charcode = str.charCodeAt(i);
        if (charcode < 0x80) utf8.push(charcode);
        else if (charcode < 0x800) {
            utf8.push(0xc0 | (charcode >> 6), 
                      0x80 | (charcode & 0x3f));
        }
        else if (charcode < 0xd800 || charcode >= 0xe000) {
            utf8.push(0xe0 | (charcode >> 12), 
                      0x80 | ((charcode>>6) & 0x3f), 
                      0x80 | (charcode & 0x3f));
        }
        // surrogate pair
        else {
            i++;
            // UTF-16 encodes 0x10000-0x10FFFF by
            // subtracting 0x10000 and splitting the
            // 20 bits of 0x0-0xFFFFF into two halves
            charcode = 0x10000 + (((charcode & 0x3ff)<<10)
                      | (str.charCodeAt(i) & 0x3ff))
            utf8.push(0xf0 | (charcode >>18), 
                      0x80 | ((charcode>>12) & 0x3f), 
                      0x80 | ((charcode>>6) & 0x3f), 
                      0x80 | (charcode & 0x3f));
        }
    }
    return utf8;
}

/*-----------------------------------------------------------------------------------------
												event
-----------------------------------------------------------------------------------------*/
KBEngine.EventInfo = function(classinst, callbackfn)
{
	this.callbackfn = callbackfn;
	this.classinst = classinst;
}

KBEngine.FiredEvent = function(evtName, evtInfo, ars)
{
	this.evtName = evtName;
	this.evtInfo = evtInfo;
	this.ars = ars;
}

KBEngine.Event = function()
{
	this._events = {};
	this._isPause = false;
	this._firedEvents = [];
	
	this.register = function(evtName, classinst, strCallback)
	{
		var callbackfn = classinst[strCallback];
		if(callbackfn == undefined)
		{
			KBEngine.ERROR_MSG('KBEngine.Event::fire: not found strCallback(' + classinst  + ")!"+strCallback);  
			return;
		}

		var evtlst = this._events[evtName];
		if(evtlst == undefined)
		{
			evtlst = [];
			this._events[evtName] = evtlst;
		}
		
		var info = new KBEngine.EventInfo(classinst, callbackfn);
		evtlst.push(info);
	}

	this.deregisterAll = function(classinst)
	{
		for(var itemkey in this._events)
		{
			this.deregister(itemkey, classinst);
		}
	}
	
	this.deregister = function(evtName, classinst)
	{
		var evtlst = this._events[evtName];

		if(evtlst == undefined)
		{
			return;
		}

		while(true)
		{
			var found = false;
			for(var i=0; i<evtlst.length; i++)
			{
				var info = evtlst[i];
				if(info.classinst == classinst)
				{
					evtlst.splice(i, 1);
					found = true;
					break;
				}
			}
			
			if(!found)
				break;
		}

		this.removeFiredEvent(evtName, classinst);
	}

	this.removeAllFiredEvent = function(classinst)
	{
		this.removeFiredEvent("", classinst);
	}

	this.removeFiredEvent = function(evtName, classinst)
	{
		var firedEvents = this._firedEvents;
		while(true)
		{
			var found = false;
			for(var i=0; i<firedEvents.length; i++)
			{
				var evt = firedEvents[i];
				if((evtName == "" || evt.evtName == evtName) && evt.evtInfo.classinst == classinst)
				{
					firedEvents.splice(i, 1);
					found = true;
					break;
				}
			}

			if(!found)
				break;
		}
	}
	
	this.fire = function()
	{
		if(arguments.length < 1)
		{
			//KBEngine.ERROR_MSG('KBEngine.Event::fire: not found eventName!');  
			return;
		}

		var evtName = arguments[0];
		var evtlst = this._events[evtName];
		
		if(evtlst == undefined)
		{
			return;			
		}
		
		var ars = [];
		for(var i=1; i<arguments.length; i++) 
			ars.push(arguments[i]);
		
		for(var i=0; i<evtlst.length; i++)
		{
			var info = evtlst[i];

			if(!this._isPause)
			{
				if(ars.length < 1)
				{
					info.callbackfn.apply(info.classinst);
				}
				else
				{
					info.callbackfn.apply(info.classinst, ars);
				}
			}
			else
			{
				var eobj = new KBEngine.FiredEvent(evtName, info, ars);
				this._firedEvents.push(eobj);
			}
		}
	}

	this.pause = function() 
	{
		this._isPause = true;
	}

	this.resume = function()
	{
		this._isPause = false;

		var firedEvents = this._firedEvents;
		while(firedEvents.length > 0)
		{
			var evt = firedEvents.shift();
			var info = evt.evtInfo;
			var ars = evt.ars;

			if(ars.length < 1)
			{
				info.callbackfn.apply(info.classinst);
			}
			else
			{
				info.callbackfn.apply(info.classinst, ars);
			}
		}
	}
}

KBEngine.Event = new KBEngine.Event();

/*-----------------------------------------------------------------------------------------
												memorystream
-----------------------------------------------------------------------------------------*/
KBEngine.MemoryStream = function(size_or_buffer)
{
	if(size_or_buffer instanceof ArrayBuffer)
	{
		this.buffer = size_or_buffer;
	}
	else
	{
		this.buffer = new ArrayBuffer(size_or_buffer);
	}

	this.rpos = 0;
	this.wpos = 0;
	
	/*
		union PackFloatXType
		{
			float	fv;
			uint32	uv;
			int		iv;
		};	
	*/
	KBEngine.MemoryStream.PackFloatXType = function()
	{
		this._unionData = new ArrayBuffer(4);
		this.fv = new Float32Array(this._unionData, 0, 1);
		this.uv = new Uint32Array(this._unionData, 0, 1);
		this.iv = new Int32Array(this._unionData, 0, 1);
	};
			
	//---------------------------------------------------------------------------------
	this.readInt8 = function()
	{
		var buf = new Int8Array(this.buffer, this.rpos, 1);
		this.rpos += 1;
		return buf[0];
	}

	this.readInt16 = function()
	{
		var v = this.readUint16();
		if(v >= 32768)
			v -= 65536;
		return v;
	}
		
	this.readInt32 = function()
	{
		var v = this.readUint32();
		if(v >= 2147483648)
			v -= 4294967296;
		return v;
	}

	this.readInt64 = function()
	{
		var lo = this.readInt32();
		var hi = this.readInt32();
		return new KBEngine.INT64(lo, hi);
	}
	
	this.readUint8 = function()
	{
		var buf = new Uint8Array(this.buffer, this.rpos, 1);
		this.rpos += 1;
		return buf[0];
	}

	this.readUint16 = function()
	{
		var buf = new Uint8Array(this.buffer, this.rpos);
		this.rpos += 2;
		return ((buf[1] & 0xff) << 8) + (buf[0] & 0xff);
	}
		
	this.readUint32 = function()
	{
		var buf = new Uint8Array(this.buffer, this.rpos);
		this.rpos += 4;
		return (buf[3] << 24) + (buf[2] << 16) + (buf[1] << 8) + buf[0];
	}

	this.readUint64 = function()
	{
		var lo = this.readUint32();
		var hi = this.readUint32();
		return new KBEngine.UINT64(lo, hi);
	}
	
	this.readFloat = function()
	{
		try
		{
			var buf = new Float32Array(this.buffer, this.rpos, 1);
		}
		catch(e)
		{
			var buf = new Float32Array(this.buffer.slice(this.rpos, this.rpos + 4));
		}
		
		this.rpos += 4;
		return buf[0];
	}

	this.readDouble = function()
	{
		try
		{
			var buf = new Float64Array(this.buffer, this.rpos, 1);
		}
		catch(e)
		{
			var buf = new Float64Array(this.buffer.slice(this.rpos, this.rpos + 8), 0, 1);
		}
		
		this.rpos += 8;
		return buf[0];
	}
	
	this.readString = function()
	{
		var buf = new Uint8Array(this.buffer, this.rpos);
		var i = 0;
		var s = "";
		
		while(true)
		{
			if(buf[i] != 0)
			{
				s += String.fromCharCode(buf[i]);
			}
			else
			{
				i++;
				break;
			}
			
			i++;
			
			if(this.rpos + i >= this.buffer.byteLength)
				throw(new Error("KBEngine.MemoryStream::readString: rpos(" + (this.rpos + i) + ")>=" + 
					this.buffer.byteLength + " overflow!"));
		}
		
		this.rpos += i;
		return s;
	}

	this.readBlob = function()
	{
		var size = this.readUint32();
		var buf = new Uint8Array(this.buffer, this.rpos, size);
		this.rpos += size;
		return buf;
	}

	this.readStream = function()
	{
		var buf = new Uint8Array(this.buffer, this.rpos, this.buffer.byteLength - this.rpos);
		this.rpos = this.buffer.byteLength;
		return new KBEngine.MemoryStream(buf);
	}
	
	this.readPackXZ = function()
	{
		var xPackData = new KBEngine.MemoryStream.PackFloatXType();
		var zPackData = new KBEngine.MemoryStream.PackFloatXType();
		
		xPackData.fv[0] = 0.0;
		zPackData.fv[0] = 0.0;

		xPackData.uv[0] = 0x40000000;
		zPackData.uv[0] = 0x40000000;
			
		var v1 = this.readUint8();
		var v2 = this.readUint8();
		var v3 = this.readUint8();

		var data = 0;
		data |= (v1 << 16);
		data |= (v2 << 8);
		data |= v3;

		xPackData.uv[0] |= (data & 0x7ff000) << 3;
		zPackData.uv[0] |= (data & 0x0007ff) << 15;

		xPackData.fv[0] -= 2.0;
		zPackData.fv[0] -= 2.0;
	
		xPackData.uv[0] |= (data & 0x800000) << 8;
		zPackData.uv[0] |= (data & 0x000800) << 20;
			
		var data = new Array(2);
		data[0] = xPackData.fv[0];
		data[1] = zPackData.fv[0];
		return data;
	}

	this.readPackY = function()
	{
		var v = this.readUint16();
		return v;
	}
	
	//---------------------------------------------------------------------------------
	this.writeInt8 = function(v)
	{
		var buf = new Int8Array(this.buffer, this.wpos, 1);
		buf[0] = v;
		this.wpos += 1;
	}

	this.writeInt16 = function(v)
	{	
		this.writeInt8(v & 0xff);
		this.writeInt8(v >> 8 & 0xff);
	}
		
	this.writeInt32 = function(v)
	{
		for(var i=0; i<4; i++)
			this.writeInt8(v >> i * 8 & 0xff);
	}

	this.writeInt64 = function(v)
	{
		this.writeInt32(v.lo);
		this.writeInt32(v.hi);
	}
	
	this.writeUint8 = function(v)
	{
		var buf = new Uint8Array(this.buffer, this.wpos, 1);
		buf[0] = v;
		this.wpos += 1;
	}

	this.writeUint16 = function(v)
	{
		this.writeUint8(v & 0xff);
		this.writeUint8(v >> 8 & 0xff);
	}
		
	this.writeUint32 = function(v)
	{
		for(var i=0; i<4; i++)
			this.writeUint8(v >> i * 8 & 0xff);
	}

	this.writeUint64 = function(v)
	{
		this.writeUint32(v.lo);
		this.writeUint32(v.hi);
	}
	
	this.writeFloat = function(v)
	{
		try
		{
			var buf = new Float32Array(this.buffer, this.wpos, 1);
			buf[0] = v;
		}
		catch(e)
		{
			var buf = new Float32Array(1);
			buf[0] = v;
			var buf1 = new Uint8Array(this.buffer);
			var buf2 = new Uint8Array(buf.buffer);
			buf1.set(buf2, this.wpos);
		}
		
		this.wpos += 4;
	}

	this.writeDouble = function(v)
	{
		try
		{
			var buf = new Float64Array(this.buffer, this.wpos, 1);
			buf[0] = v;
		}
		catch(e)
		{
			var buf = new Float64Array(1);
			buf[0] = v;
			var buf1 = new Uint8Array(this.buffer);
			var buf2 = new Uint8Array(buf.buffer);
			buf1.set(buf2, this.wpos);
		}

		this.wpos += 8;
	}

	this.writeBlob = function(v)
	{
		var size = v.length;
		if(size + 4> this.space())
		{
			KBEngine.ERROR_MSG("memorystream::writeBlob: no free!");
			return;
		}
		
		this.writeUint32(size);
		var buf = new Uint8Array(this.buffer, this.wpos, size);
		
		if(typeof(v) == "string")
		{
			for(var i=0; i<size; i++)
			{
				buf[i] = v.charCodeAt(i);
			}
		}
		else
		{
			for(var i=0; i<size; i++)
			{
				buf[i] = v[i];
			}
		}
		
		this.wpos += size;
	}
	
	this.writeString = function(v)
	{
		if(v.length > this.space())
		{
			KBEngine.ERROR_MSG("memorystream::writeString: no free!");
			return;
		}
		
		var buf = new Uint8Array(this.buffer, this.wpos);
		var i = 0;
		for(var idx=0; idx<v.length; idx++)
		{
			buf[i++] = v.charCodeAt(idx);
		}
		
		buf[i++] = 0;
		this.wpos += i;
	}

	this.append = function(stream, offset, size)
	{
		if(!(stream instanceof KBEngine.MemoryStream)) 
		{
			KBEngine.ERROR_MSG("MemoryStream::append(): stream must be MemoryStream instances");
			return;
		}

		if(size > this.space())
		{
			this.buffer = ArrayBuffer.transfer(this.buffer, this.buffer.byteLength + size * 2);
		}

		var buf = new Uint8Array(this.buffer, this.wpos, size);
		buf.set(new Uint8Array(stream.buffer, offset, size), 0);
		this.wpos += size;
	}
	
	//---------------------------------------------------------------------------------
	this.readSkip = function(v)
	{
		this.rpos += v;
	}
	
	//---------------------------------------------------------------------------------
	this.space = function()
	{
		return this.buffer.byteLength - this.wpos;
	}

	//---------------------------------------------------------------------------------
	this.length = function()
	{
		return this.wpos - this.rpos;
	}

	//---------------------------------------------------------------------------------
	this.readEOF = function()
	{
		return this.buffer.byteLength - this.rpos <= 0;
	}

	//---------------------------------------------------------------------------------
	this.done = function()
	{
		this.rpos = this.wpos;
	}
	
	//---------------------------------------------------------------------------------
	this.getbuffer = function(v)
	{
		return this.buffer.slice(this.rpos, this.wpos);
	}

	//---------------------------------------------------------------------------------
	this.size = function()
	{
		return this.buffer.byteLength;
	}

	//---------------------------------------------------------------------------------
	this.clear = function()
	{
		this.rpos = 0;
		this.wpos = 0;

		if(this.buffer.byteLength > KBEngine.PACKET_MAX_SIZE)
			this.buffer = new ArrayBuffer(KBEngine.PACKET_MAX_SIZE);
	}
}

/*-----------------------------------------------------------------------------------------
												bundle
-----------------------------------------------------------------------------------------*/
KBEngine.Bundle = function()
{
	this.memorystreams = new Array();
	this.stream = new KBEngine.MemoryStream(KBEngine.PACKET_MAX_SIZE_TCP);
	
	this.numMessage = 0;
	this.messageLengthBuffer = null;
	this.messageLength = 0;
	this.msgtype = null;
	
	//---------------------------------------------------------------------------------
	this.newMessage = function(msgtype)
	{
		this.fini(false);
		
		this.msgtype = msgtype;
		this.numMessage += 1;
		
		if(this.msgtype.length == -1)
		{
			this.messageLengthBuffer = new Uint8Array(this.stream.buffer, this.stream.wpos + KBEngine.MESSAGE_ID_LENGTH, 2);
		}
		
		this.writeUint16(msgtype.id);
		
		if(this.messageLengthBuffer)
		{
			this.writeUint16(0);
			this.messageLengthBuffer[0] = 0;
			this.messageLengthBuffer[1] = 0;
			this.messageLength = 0;
		}
	}

	//---------------------------------------------------------------------------------
	this.writeMsgLength = function(v)
	{
		if(this.messageLengthBuffer)
		{
			this.messageLengthBuffer[0] = v & 0xff;
			this.messageLengthBuffer[1] = v >> 8 & 0xff;
		}
	}
	
	//---------------------------------------------------------------------------------
	this.fini = function(issend)
	{
		if(this.numMessage > 0)
		{
			this.writeMsgLength(this.messageLength);
			if(this.stream)
				this.memorystreams.push(this.stream);
		}
		
		if(issend)
		{
			this.messageLengthBuffer = null;
			this.numMessage = 0;
			this.msgtype = null;
		}
	}
	
	//---------------------------------------------------------------------------------
	this.send = function(network)
	{
		this.fini(true);
		
		for(var i=0; i<this.memorystreams.length; i++)
		{
			var tmpStream = this.memorystreams[i];
			network.send(tmpStream.getbuffer());
		}
		
		this.memorystreams = new Array();
		this.stream = new KBEngine.MemoryStream(KBEngine.PACKET_MAX_SIZE_TCP);
	}
	
	//---------------------------------------------------------------------------------
	this.checkStream = function(v)
	{
		if(v > this.stream.space())
		{
			this.memorystreams.push(this.stream);
			this.stream = new KBEngine.MemoryStream(KBEngine.PACKET_MAX_SIZE_TCP);
		}

		this.messageLength += v;
	}
	
	//---------------------------------------------------------------------------------
	this.writeInt8 = function(v)
	{
		this.checkStream(1);
		this.stream.writeInt8(v);
	}

	this.writeInt16 = function(v)
	{
		this.checkStream(2);
		this.stream.writeInt16(v);
	}
		
	this.writeInt32 = function(v)
	{
		this.checkStream(4);
		this.stream.writeInt32(v);
	}

	this.writeInt64 = function(v)
	{
		this.checkStream(8);
		this.stream.writeInt64(v);
	}
	
	this.writeUint8 = function(v)
	{
		this.checkStream(1);
		this.stream.writeUint8(v);
	}

	this.writeUint16 = function(v)
	{
		this.checkStream(2);
		this.stream.writeUint16(v);
	}
		
	this.writeUint32 = function(v)
	{
		this.checkStream(4);
		this.stream.writeUint32(v);
	}

	this.writeUint64 = function(v)
	{
		this.checkStream(8);
		this.stream.writeUint64(v);
	}
	
	this.writeFloat = function(v)
	{
		this.checkStream(4);
		this.stream.writeFloat(v);
	}

	this.writeDouble = function(v)
	{
		this.checkStream(8);
		this.stream.writeDouble(v);
	}
	
	this.writeString = function(v)
	{
		this.checkStream(v.length + 1);
		this.stream.writeString(v);
	}
	
	this.writeBlob = function(v)
	{
		this.checkStream(v.length + 4);
		this.stream.writeBlob(v);
	}
}

/*-----------------------------------------------------------------------------------------
												messages
-----------------------------------------------------------------------------------------*/
KBEngine.reader = new KBEngine.MemoryStream(0);
KBEngine.datatype2id = {};

KBEngine.mappingDataType = function(writer, argType)
{
	KBEngine.datatype2id = {};
	KBEngine.datatype2id["STRING"] = 1;
	KBEngine.datatype2id["STD::STRING"] = 1;

	KBEngine.datatype2id["UINT8"] = 2;
	KBEngine.datatype2id["BOOL"] = 2;
	KBEngine.datatype2id["DATATYPE"] = 2;
	KBEngine.datatype2id["CHAR"] = 2;
	KBEngine.datatype2id["DETAIL_TYPE"] = 2;
	KBEngine.datatype2id["ENTITYCALL_CALL_TYPE"] = 2;

	KBEngine.datatype2id["UINT16"] = 3;
	KBEngine.datatype2id["UNSIGNED SHORT"] = 3;
	KBEngine.datatype2id["SERVER_ERROR_CODE"] = 3;
	KBEngine.datatype2id["ENTITY_TYPE"] = 3;
	KBEngine.datatype2id["ENTITY_PROPERTY_UID"] = 3;
	KBEngine.datatype2id["ENTITY_METHOD_UID"] = 3;
	KBEngine.datatype2id["ENTITY_SCRIPT_UID"] = 3;
	KBEngine.datatype2id["DATATYPE_UID"] = 3;

	KBEngine.datatype2id["UINT32"] = 4;
	KBEngine.datatype2id["UINT"] = 4;
	KBEngine.datatype2id["UNSIGNED INT"] = 4;
	KBEngine.datatype2id["ARRAYSIZE"] = 4;
	KBEngine.datatype2id["SPACE_ID"] = 4;
	KBEngine.datatype2id["GAME_TIME"] = 4;
	KBEngine.datatype2id["TIMER_ID"] = 4;

	KBEngine.datatype2id["UINT64"] = 5;
	KBEngine.datatype2id["DBID"] = 5;
	KBEngine.datatype2id["COMPONENT_ID"] = 5;

	KBEngine.datatype2id["INT8"] = 6;
	KBEngine.datatype2id["COMPONENT_ORDER"] = 6;

	KBEngine.datatype2id["INT16"] = 7;
	KBEngine.datatype2id["SHORT"] = 7;

	KBEngine.datatype2id["INT32"] = 8;
	KBEngine.datatype2id["INT"] = 8;
	KBEngine.datatype2id["ENTITY_ID"] = 8;
	KBEngine.datatype2id["CALLBACK_ID"] = 8;
	KBEngine.datatype2id["COMPONENT_TYPE"] = 8;

	KBEngine.datatype2id["INT64"] = 9;

	KBEngine.datatype2id["PYTHON"] = 10;
	KBEngine.datatype2id["PY_DICT"] = 10;
	KBEngine.datatype2id["PY_TUPLE"] = 10;
	KBEngine.datatype2id["PY_LIST"] = 10;

	KBEngine.datatype2id["BLOB"] = 11;

	KBEngine.datatype2id["UNICODE"] = 12;

	KBEngine.datatype2id["FLOAT"] = 13;

	KBEngine.datatype2id["DOUBLE"] = 14;

	KBEngine.datatype2id["VECTOR2"] = 15;

	KBEngine.datatype2id["VECTOR3"] = 16;

	KBEngine.datatype2id["VECTOR4"] = 17;

	KBEngine.datatype2id["FIXED_DICT"] = 18;

	KBEngine.datatype2id["ARRAY"] = 19;

	KBEngine.datatype2id["ENTITYCALL"] = 20;
}

KBEngine.mappingDataType();

KBEngine.bindwriter = function(writer, argType)
{
	if(argType == KBEngine.datatype2id["UINT8"])
	{
		return writer.writeUint8;
	}
	else if(argType == KBEngine.datatype2id["UINT16"])
	{
		return writer.writeUint16;
	}
	else if(argType == KBEngine.datatype2id["UINT32"])
	{
		return writer.writeUint32;
	}
	else if(argType == KBEngine.datatype2id["UINT64"])
	{
		return writer.writeUint64;
	}
	else if(argType == KBEngine.datatype2id["INT8"])
	{
		return writer.writeInt8;
	}
	else if(argType == KBEngine.datatype2id["INT16"])
	{
		return writer.writeInt16;
	}
	else if(argType == KBEngine.datatype2id["INT32"])
	{
		return writer.writeInt32;
	}
	else if(argType == KBEngine.datatype2id["INT64"])
	{
		return writer.writeInt64;
	}
	else if(argType == KBEngine.datatype2id["FLOAT"])
	{
		return writer.writeFloat;
	}
	else if(argType == KBEngine.datatype2id["DOUBLE"])
	{
		return writer.writeDouble;
	}
	else if(argType == KBEngine.datatype2id["STRING"])
	{
		return writer.writeString;
	}
	else if(argType == KBEngine.datatype2id["FIXED_DICT"])
	{
		return writer.writeStream;
	}
	else if(argType == KBEngine.datatype2id["ARRAY"])
	{
		return writer.writeStream;
	}
	else
	{
		return writer.writeStream;
	}
}

KBEngine.bindReader = function(argType)
{
	if(argType == KBEngine.datatype2id["UINT8"])
	{
		return KBEngine.reader.readUint8;
	}
	else if(argType == KBEngine.datatype2id["UINT16"])
	{
		return KBEngine.reader.readUint16;
	}
	else if(argType == KBEngine.datatype2id["UINT32"])
	{
		return KBEngine.reader.readUint32;
	}
	else if(argType == KBEngine.datatype2id["UINT64"])
	{
		return KBEngine.reader.readUint64;
	}
	else if(argType == KBEngine.datatype2id["INT8"])
	{
		return KBEngine.reader.readInt8;
	}
	else if(argType == KBEngine.datatype2id["INT16"])
	{
		return KBEngine.reader.readInt16;
	}
	else if(argType == KBEngine.datatype2id["INT32"])
	{
		return KBEngine.reader.readInt32;
	}
	else if(argType == KBEngine.datatype2id["INT64"])
	{
		return KBEngine.reader.readInt64;
	}
	else if(argType == KBEngine.datatype2id["FLOAT"])
	{
		return KBEngine.reader.readFloat;
	}
	else if(argType == KBEngine.datatype2id["DOUBLE"])
	{
		return KBEngine.reader.readDouble;
	}
	else if(argType == KBEngine.datatype2id["STRING"])
	{
		return KBEngine.reader.readString;
	}
	else if(argType == KBEngine.datatype2id["PYTHON"])
	{
		return KBEngine.reader.readStream;
	}
	else if(argType == KBEngine.datatype2id["VECTOR2"])
	{
		return KBEngine.reader.readStream;
	}
	else if(argType == KBEngine.datatype2id["VECTOR3"])
	{
		return KBEngine.reader.readStream;
	}
	else if(argType == KBEngine.datatype2id["VECTOR4"])
	{
		return KBEngine.reader.readStream;
	}
	else if(argType == KBEngine.datatype2id["BLOB"])
	{
		return KBEngine.reader.readStream;
	}
	else if(argType == KBEngine.datatype2id["UNICODE"])
	{
		return KBEngine.reader.readStream;
	}
	else if(argType == KBEngine.datatype2id["FIXED_DICT"])
	{
		return KBEngine.reader.readStream;
	}
	else if(argType == KBEngine.datatype2id["ARRAY"])
	{
		return KBEngine.reader.readStream;
	}
	else
	{
		return KBEngine.reader.readStream;
	}
}
	
KBEngine.Message = function(id, name, length, argstype, args, handler)
{
	this.id = id;
	this.name = name;
	this.length = length;
	this.argsType = argstype;
	
	// 绑定前先把原始 utype 存一份：bindReader 会把它们换成读取函数，
	// 类型信息就丢了。协议表导出需要原始值。
	this.rawArgs = args.slice();

	// 绑定执行
	for(var i=0; i<args.length; i++)
	{
		args[i] = KBEngine.bindReader(args[i]);
	}
	
	this.args = args;
	this.handler = handler;
	
	this.createFromStream = function(msgstream)
	{
		if(this.args.length <= 0)
			return msgstream;
		
		var result = new Array(this.args.length);
		for(var i=0; i<this.args.length; i++)
		{
			result[i] = this.args[i].call(msgstream);
		}
		
		return result;
	}
	
	this.handleMessage = function(msgstream)
	{
		if(this.handler == null)
		{
			KBEngine.ERROR_MSG("KBEngine.Message::handleMessage: interface(" + this.name + "/" + this.id + ") no implement!");  
			return;
		}

		if(this.args.length <= 0)
		{
			if(this.argsType < 0)
				this.handler(msgstream);
			else
				this.handler();
		}
		else
		{
			this.handler.apply(KBEngine.app, this.createFromStream(msgstream));
		}
	}
}

// 上行消息
KBEngine.messages = {};
KBEngine.messages["loginapp"] = {};
KBEngine.messages["baseapp"] = {};
KBEngine.clientmessages = {};

KBEngine.messages["Loginapp_importClientMessages"] = new KBEngine.Message(5, "importClientMessages", 0, 0, new Array(), null);
KBEngine.messages["Baseapp_importClientMessages"] = new KBEngine.Message(207, "importClientMessages", 0, 0, new Array(), null);
KBEngine.messages["Baseapp_importClientEntityDef"] = new KBEngine.Message(208, "importClientEntityDef", 0, 0, new Array(), null);
KBEngine.messages["onImportClientMessages"] = new KBEngine.Message(518, "onImportClientMessages", -1, -1, new Array(), null);

KBEngine.bufferedCreateEntityMessages = {};

/*-----------------------------------------------------------------------------------------
												math
-----------------------------------------------------------------------------------------*/
KBEngine.Vector2 = KBEngine.Class.extend(
{
		ctor:function (x, y) {
			this.x = x;
			this.y = y;
			return true;
		},
	
		distance : function(pos)
		{
			var x = pos.x - this.x;
			var y = pos.y - this.y;
			return Math.sqrt(x * x + y * y);
		},

		add : function(vec3)
		{
			this.x += vec3.x;
			this.y += vec3.y;
			return this;
		},

		sub: function(vec3)
		{
			this.x -= vec3.x;
			this.y -= vec3.y;
			return this;
		},

		mul: function(num)
		{
			this.x *= num;
			this.y *= num;
			return this;
		},

		div: function(num)
		{
			this.x /= num;
			this.y /= num;
			return this;
		},

		neg: function()
		{
			this.x = -this.x;
			this.y = -this.y;
			return this;
		}
});

KBEngine.Vector3 = KBEngine.Class.extend(
{
    ctor:function (x, y, z) {
		this.x = x;
		this.y = y;
		this.z = z;
        return true;
    },

    distance : function(pos)
    {
    	var x = pos.x - this.x;
    	var y = pos.y - this.y;
    	var z = pos.z - this.z;
    	return Math.sqrt(x * x + y * y + z * z);
	},
	
	//向量加法
	add : function(vec3)
	{
		this.x += vec3.x;
		this.y += vec3.y;
		this.z += vec3.z;
		return this;
	},

	//向量减法
	sub: function(vec3)
	{
		this.x -= vec3.x;
		this.y -= vec3.y;
		this.z -= vec3.z;
		return this;
	},

	//向量乘法
	mul: function(num)
	{
		this.x *= num;
		this.y *= num;
		this.z *= num;
		return this;
	},

	//向量除法
	div: function(num)
	{
		this.x /= num;
		this.y /= num;
		this.z /= num;
		return this;
	},

	// 向量取反
	neg: function()
	{
		this.x = -this.x;
		this.y = -this.y;
		this.z = -this.z;
		return this;
	}
});

KBEngine.Vector4 = KBEngine.Class.extend(
{
	ctor:function (x, y, z, w) {
		this.x = x;
		this.y = y;
		this.z = z;
		this.w = w;
		return true;
	},

	distance : function(pos)
	{
		var x = pos.x - this.x;
		var y = pos.y - this.y;
		var z = pos.z - this.z;
		var w = pos.w - this.w;
		return Math.sqrt(x * x + y * y + z * z + w * w );
	},

	add : function(vec4)
	{
		this.x += vec4.x;
		this.y += vec4.y;
		this.z += vec4.z;
		this.w += vec4.w;
		return this;
	},

	sub: function(vec4)
	{
		this.x -= vec4.x;
		this.y -= vec4.y;
		this.z -= vec4.z;
		this.w -= vec4.w;
		return this;
	},

	mul: function(num)
	{
		this.x *= num;
		this.y *= num;
		this.z *= num;
		this.w *= num;
		return this;
	},

	div: function(num)
	{
		this.x /= num;
		this.y /= num;
		this.z /= num;
		this.w /= num;
		return this;
	},

	neg: function()
	{
		this.x = -this.x;
		this.y = -this.y;
		this.z = -this.z;
		this.w = -this.w;
		return this;
	}
});

KBEngine.clampf = function (value, min_inclusive, max_inclusive) 
{
    if (min_inclusive > max_inclusive) {
        var temp = min_inclusive;
        min_inclusive = max_inclusive;
        max_inclusive = temp;
    }
    return value < min_inclusive ? min_inclusive : value < max_inclusive ? value : max_inclusive;
};

KBEngine.int82angle = function(angle/*int8*/, half/*bool*/)
{
	return angle * (Math.PI / (half ? 254.0 : 128.0));
};

KBEngine.angle2int8 = function(v/*float*/, half/*bool*/)
{
	var angle = 0;
	if(!half)
	{
		angle = Math.floor((v * 128.0) / float(Math.PI) + 0.5);
	}
	else
	{
		angle = KBEngine.clampf(floorf( (v * 254.0) / float(Math.PI) + 0.5), -128.0, 127.0);
	}

	return angle;
};

/*-----------------------------------------------------------------------------------------
												entity
-----------------------------------------------------------------------------------------*/
KBEngine.Entity = KBEngine.Class.extend(
{
    ctor:function () {
		this.id = 0;
		this.className = "";
		this.position = new KBEngine.Vector3(0.0, 0.0, 0.0);
		this.direction = new KBEngine.Vector3(0.0, 0.0, 0.0);
		this.velocity = 0.0
			
		this.cell = null;
		this.base = null;
		
		// enterworld之后设置为true
		this.inWorld = false;
		
		// __init__调用之后设置为true
		this.inited = false;
		
		// 是否被控制
		this.isControlled = false;

		this.entityLastLocalPos = new KBEngine.Vector3(0.0, 0.0, 0.0);
		this.entityLastLocalDir = new KBEngine.Vector3(0.0, 0.0, 0.0);
		
		// 玩家是否在地面上
		this.isOnGround = false;
		this.bReSendFull = false;   //是否获取全量

        return true;
    },
    
    // 与服务端实体脚本中__init__类似, 代表初始化实体
	__init__ : function()
	{
	},

	callPropertysSetMethods : function()
	{
		var currModule = KBEngine.moduledefs[this.className];
		for(var name in currModule.propertys)
		{
			var propertydata = currModule.propertys[name];
			var properUtype = propertydata[0];
			var name = propertydata[2];
			var setmethod = propertydata[5];
			var flags = propertydata[6];
			var oldval = this[name];
			
			if(setmethod != null)
			{
				// base类属性或者进入世界后cell类属性会触发set_*方法
				// ED_FLAG_BASE_AND_CLIENT、ED_FLAG_BASE
				if(flags == 0x00000020 || flags == 0x00000040)
				{
					if(this.inited && !this.inWorld)
						setmethod.call(this, oldval);
				}
				else
				{
					if(this.inWorld)
					{
						if(flags == 0x00000008 || flags == 0x00000010)
						{
							if(!this.isPlayer())
								continue;
						}
						
						setmethod.call(this, oldval);
					}
				}
			}
		};
	},

	onDestroy : function()
	{
	},

	onControlled : function(bIsControlled)
	{
	},

	isPlayer : function()
	{
		return this.id == KBEngine.app.entity_id;
	},

	baseCall : function()
	{



		if(arguments.length < 1)
		{
			KBEngine.ERROR_MSG('KBEngine.Entity::baseCall: not fount interfaceName!');  
			return;
		}

		if(this.base == undefined)
		{
			KBEngine.ERROR_MSG('KBEngine.Entity::baseCall: base is None!');  
			return;			
		}
		
		var method = KBEngine.moduledefs[this.className].base_methods[arguments[0]];

		if(method == undefined)
		{
			KBEngine.ERROR_MSG("KBEngine.Entity::baseCall: The server did not find the def_method(" + this.className + "." + arguments[0] + ")!");
			return;
		}

		var methodID = method[0];
		var args = method[3];

		if(arguments[0] != "reqHeart")
		{
			let msg = "";
			for(var i=0; i<arguments.length; i++)
			{
				msg += arguments[i];
				msg += " ";
			}
			KBEngine.INFO_MSG('C->S:'+msg); 
		}
		

		
		if(arguments.length - 1 != args.length)
		{
			KBEngine.ERROR_MSG("KBEngine.Entity::baseCall: args(" + (arguments.length - 1) + "!= " + args.length + ") size is error!");  
			return;
		}
		

		
		try
		{
			this.base.newCall();
			this.base.bundle.writeUint16(methodID);
			for(var i=0; i<args.length; i++)
			{
				if(args[i].isSameType(arguments[i + 1]))
				{
					args[i].addToStream(this.base.bundle, arguments[i + 1]);
				}
				else
				{
					throw new Error("KBEngine.Entity::baseCall: arg[" + i + "] is error!");
				}
			}

			this.base.sendCall();
		}
		catch(e)
		{
			KBEngine.ERROR_MSG(e.toString());
			KBEngine.ERROR_MSG('KBEngine.Entity::baseCall: args is error!');
			this.base.bundle = null;
			return;
		}
		
		
	},
	
	cellCall : function()
	{
		if(arguments.length < 1)
		{
			KBEngine.ERROR_MSG('KBEngine.Entity::cellCall: not fount interfaceName!');  
			return;
		}
		
		if(this.cell == undefined)
		{
			KBEngine.ERROR_MSG('KBEngine.Entity::cellCall: cell is None!');  
			return;			
		}
		
		var method = KBEngine.moduledefs[this.className].cell_methods[arguments[0]];
		
		if(method == undefined)
		{
			KBEngine.ERROR_MSG("KBEngine.Entity::cellCall: The server did not find the def_method(" + this.className + "." + arguments[0] + ")!");
			return;
		}
		
		var methodID = method[0];
		var args = method[3];
		
		if(arguments.length - 1 != args.length)
		{
			KBEngine.ERROR_MSG("KBEngine.Entity::cellCall: args(" + (arguments.length - 1) + "!= " + args.length + ") size is error!");  
			return;
		}
		
		this.cell.newCall();
		this.cell.bundle.writeUint16(methodID);
		
		try
		{
			for(var i=0; i<args.length; i++)
			{
				if(args[i].isSameType(arguments[i + 1]))
				{
					args[i].addToStream(this.cell.bundle, arguments[i + 1]);
				}
				else
				{
					throw new Error("KBEngine.Entity::cellCall: arg[" + i + "] is error!");
				}
			}
		}
		catch(e)
		{
			KBEngine.ERROR_MSG(e.toString());
			KBEngine.ERROR_MSG('KBEngine.Entity::cellCall: args is error!');
			this.cell.bundle = null;
			return;
		}
		
		this.cell.sendCall();
	},
	
	enterWorld : function()
	{
		KBEngine.INFO_MSG(this.className + '::enterWorld: ' + this.id); 
		this.inWorld = true;
		this.onEnterWorld();
		
		KBEngine.Event.fire(KBEngine.EventTypes.onEnterWorld, this);
	},

	onEnterWorld : function()
	{
	},
		
	leaveWorld : function()
	{
		KBEngine.INFO_MSG(this.className + '::leaveWorld: ' + this.id); 
		this.inWorld = false;
		this.onLeaveWorld();
		KBEngine.Event.fire(KBEngine.EventTypes.onLeaveWorld, this);
	},

	onLeaveWorld : function()
	{
	},
		
	enterSpace : function()
	{
		KBEngine.INFO_MSG(this.className + '::enterSpace: ' + this.id); 
		this.onEnterSpace();
		KBEngine.Event.fire(KBEngine.EventTypes.onEnterSpace, this);
		
		// 要立即刷新表现层对象的位置
		KBEngine.Event.fire(KBEngine.EventTypes.set_position, this);
		KBEngine.Event.fire(KBEngine.EventTypes.set_direction, this);
	},

	onEnterSpace : function()
	{
	},
		
	leaveSpace : function()
	{
		KBEngine.INFO_MSG(this.className + '::leaveSpace: ' + this.id); 
		this.onLeaveSpace();
		KBEngine.Event.fire("onLeaveSpace", this);
	},

	onLeaveSpace : function()
	{
	},
		
	set_position : function(old)
	{
		// KBEngine.DEBUG_MSG(this.className + "::set_position: " + old);  
		
		if(this.isPlayer())
		{
			KBEngine.app.entityServerPos.x = this.position.x;
			KBEngine.app.entityServerPos.y = this.position.y;
			KBEngine.app.entityServerPos.z = this.position.z;
		}
		
		KBEngine.Event.fire(KBEngine.EventTypes.set_position, this);
	},

	onUpdateVolatileData : function()
	{
	},
	
	set_direction : function(old)
	{
		// KBEngine.DEBUG_MSG(this.className + "::set_direction: " + old);  
		KBEngine.Event.fire(KBEngine.EventTypes.set_direction, this);
	},

	//-----------------------------此处追加需要监听的set事件-----------------------------------
	set_gold(old)
	{
		KBEngine.Event.fire("set_gold",this.old);
	},
	set_gold2(old)
	{
		KBEngine.Event.fire("set_gold2",this.old);
	},
	set_name(old)
	{
		KBEngine.Event.fire("set_name",this.name);
	},
	set_level(old)
	{
		KBEngine.Event.fire("set_level",this.level);
	},
	set_photo(old)
	{
		KBEngine.Event.fire("set_photo");
	},
	set_stone(old)
	{		
		KBEngine.Event.fire("set_stone", this.old);
	},
	set_hongli(old)
	{            
		KBEngine.Event.fire("set_hongli");
	},
	set_playcount_status(old)
	{
		KBEngine.Event.fire("set_playcount_status");
	},
	set_playcount_count(old)
	{
		KBEngine.Event.fire("set_playcount_count");
	},
	set_super_percent(old)
	{
		KBEngine.Event.fire("set_super_percent");
	},
	set_bigagentid(old)
	{
		KBEngine.Event.fire("set_bigagentid");
	},
	set_bigagentid2(old)
	{
		KBEngine.Event.fire("set_bigagentid2");
	},
	set_supperAgentID(old)
	{
		KBEngine.Event.fire("set_supperAgentID");
	},
	set_client_status(old)
	{
		KBEngine.Event.fire("set_client_status");
	},
	set_anti_theft_on(old)
	{
		KBEngine.Event.fire("set_anti_theft_on", this.anti_theft_on);
	},
	set_guuid(old)
	{
		KBEngine.Event.fire("set_guuid", this.guuid);
	},
	// 靓号：后台绑定后由服务器以 account 属性下发，客户端只做展示，不参与业务键。
	set_custom_id(old)
	{
		KBEngine.Event.fire("set_custom_id", this.custom_id);
	},
	set_club_gold(old)
	{
		KBEngine.Event.fire("set_club_gold", this.club_gold);
	},	
	set_club_join(old)
	{
		KBEngine.Event.fire("set_club_join", this.club_join);
	},
	set_club_make(old)
	{
		KBEngine.Event.fire("set_club_make", this.club_make);
	},
	set_club_gold2(old)
	{
		KBEngine.Event.fire("set_clubgold2", this.club_gold2);
	},
	set_club_join2(old)
	{
		KBEngine.Event.fire("set_club_join2", this.club_join2);
	},
	set_club_make2(old)
	{
		KBEngine.Event.fire("set_club_make2", this.club_make2);
	},
	set_club_manage(old)
	{
		KBEngine.Event.fire("set_club_manage", this.club_manage);
	},
	set_union_manage(old)
	{
		KBEngine.Event.fire("set_union_manage", this.union_manage);
	},
	set_chiefAgentID(old)
	{
		KBEngine.Event.fire("set_chiefAgentID");
	},
	set_role(old)
	{
		KBEngine.Event.fire("set_role");
	},
	set_jiangli(old) //总裁未提取
	{
		KBEngine.Event.fire("set_jiangli");
	},


	set_all_hongli(old)
	{
		KBEngine.Event.fire("set_all_hongli");
	},
	set_use_hongli(old)
	{
		KBEngine.Event.fire("set_use_hongli");
	},
	set_fenhong(old)
	{
		KBEngine.Event.fire("set_fenhong");
	},
	set_use_fenhong(old)
	{
		KBEngine.Event.fire("set_use_fenhong");
	},
	set_use_all_fenhong(old)
	{
		KBEngine.Event.fire("set_use_all_fenhong");
	},
	set_big_percent(old)
	{
		KBEngine.Event.fire("set_big_percent");
	},
	//奖池收益
	set_hongli2(old)
	{            
		KBEngine.Event.fire("set_hongli2");
	},
	set_all_hongli2(old)
	{
		KBEngine.Event.fire("set_all_hongli2");
	},
	set_use_hongli2(old)
	{
		KBEngine.Event.fire("set_use_hongli2");
	},
	set_client_prop(old)
	{
		KBEngine.Event.fire("set_client_prop");
	},
	set_paper(old)
	{
		KBEngine.Event.fire("set_paper",this.old);
	},




});

/*-----------------------------------------------------------------------------------------
												EntityCall
-----------------------------------------------------------------------------------------*/
KBEngine.ENTITYCALL_TYPE_CELL = 0;
KBEngine.ENTITYCALL_TYPE_BASE = 1;

KBEngine.EntityCall = function()
{
	this.id = 0;
	this.className = "";
	this.type = KBEngine.ENTITYCALL_TYPE_CELL;
	this.networkInterface = KBEngine.app;
	
	this.bundle = null;
	
	this.isBase = function()
	{
		return this.type == KBEngine.ENTITYCALL_TYPE_BASE;
	}

	this.isCell = function()
	{
		return this.type == KBEngine.ENTITYCALL_TYPE_CELL;
	}
	
	this.newCall = function()
	{  
		if(this.bundle == null)
			this.bundle = new KBEngine.Bundle();
		
		if(this.type == KBEngine.ENTITYCALL_TYPE_CELL)
			this.bundle.newMessage(KBEngine.messages.Baseapp_onRemoteCallCellMethodFromClient);
		else
			this.bundle.newMessage(KBEngine.messages.Entity_onRemoteMethodCall);

		this.bundle.writeInt32(this.id);
		
		return this.bundle;
	}
	
	this.sendCall = function(bundle)
	{
		if(bundle == undefined)
			bundle = this.bundle;
		
		bundle.send(this.networkInterface);
		
		if(this.bundle == bundle)
			this.bundle = null;
	}
}

/*-----------------------------------------------------------------------------------------
												entitydef
-----------------------------------------------------------------------------------------*/
KBEngine.moduledefs = {};
KBEngine.datatypes = {};

KBEngine.DATATYPE_UINT8 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readUint8.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeUint8(v);
	}

	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		if(typeof(v) != "number")
		{
			return false;
		}
		
		if(v < 0 || v > 0xff)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_UINT16 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readUint16.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeUint16(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		if(typeof(v) != "number")
		{
			return false;
		}
		
		if(v < 0 || v > 0xffff)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_UINT32 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readUint32.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeUint32(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		if(typeof(v) != "number")
		{
			return false;
		}
		
		if(v < 0 || v > 0xffffffff)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_UINT64 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readUint64.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeUint64(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		return v instanceof KBEngine.UINT64;
	}
}

KBEngine.DATATYPE_INT8 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readInt8.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeInt8(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		if(typeof(v) != "number")
		{
			return false;
		}
		
		if(v < -0x80 || v > 0x7f)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_INT16 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readInt16.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeInt16(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		if(typeof(v) != "number")
		{
			return false;
		}
		
		if(v < -0x8000 || v > 0x7fff)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_INT32 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readInt32.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeInt32(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		if(typeof(v) != "number")
		{
			return false;
		}
		
		if(v < -0x80000000 || v > 0x7fffffff)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_INT64 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readInt64.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeInt64(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseInt(v);
	}
	
	this.isSameType = function(v)
	{
		return v instanceof KBEngine.INT64;
	}
}

KBEngine.DATATYPE_FLOAT = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readFloat.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeFloat(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseFloat(v);
	}
	
	this.isSameType = function(v)
	{
		return typeof(v) == "number";
	}
}

KBEngine.DATATYPE_DOUBLE = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readDouble.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeDouble(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return parseFloat(v);
	}
	
	this.isSameType = function(v)
	{
		return typeof(v) == "number";
	}
}

KBEngine.DATATYPE_STRING = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return KBEngine.reader.readString.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeString(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		if(typeof(v) == "string")
			return v;
		
		return "";
	}
	
	this.isSameType = function(v)
	{
		return typeof(v) == "string";
	}
}

KBEngine.DATATYPE_VECTOR2 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		if(KBEngine.CLIENT_NO_FLOAT)
		{
			var x = KBEngine.reader.readInt32.call(stream);
			var y = KBEngine.reader.readInt32.call(stream);
			return new KBEngine.Vector2(x, y);
		}
		else
		{
			var x = KBEngine.reader.readFloat.call(stream);
			var y = KBEngine.reader.readFloat.call(stream);
			return new KBEngine.Vector2(x, y);
		}
		
		return undefined;
	}
	
	this.addToStream = function(stream, v)
	{
		if(KBEngine.CLIENT_NO_FLOAT)
		{
			stream.writeInt32(v.x);
			stream.writeInt32(v.y);
		}
		else
		{
			stream.writeFloat(v.x);
			stream.writeFloat(v.y);			
		}
	}
	
	this.parseDefaultValStr = function(v)
	{
		return new KBEngine.Vector2(0.0, 0.0);
	}
	
	this.isSameType = function(v)
	{
		if(! v instanceof KBEngine.Vector2)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_VECTOR3 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		if(KBEngine.CLIENT_NO_FLOAT)
		{
			var x = KBEngine.reader.readInt32.call(stream);
			var y = KBEngine.reader.readInt32.call(stream);
			var z = KBEngine.reader.readInt32.call(stream);
			return new KBEngine.Vector3(x, y, z);
		}
		else
		{
			var x = KBEngine.reader.readFloat.call(stream);
			var y = KBEngine.reader.readFloat.call(stream);
			var z = KBEngine.reader.readFloat.call(stream);
			return new KBEngine.Vector3(x, y, z);
		}
	
		return undefined;
	}
	
	this.addToStream = function(stream, v)
	{
		if(KBEngine.CLIENT_NO_FLOAT)
		{
			stream.writeInt32(v.x);
			stream.writeInt32(v.y);
			stream.writeInt32(v.z);
		}
		else
		{
			stream.writeFloat(v.x);
			stream.writeFloat(v.y);
			stream.writeFloat(v.z);
		}
	}
	
	this.parseDefaultValStr = function(v)
	{
		return new KBEngine.Vector3(0.0, 0.0, 0.0);
	}
	
	this.isSameType = function(v)
	{
		if(! v instanceof KBEngine.Vector3)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_VECTOR4 = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		if(KBEngine.CLIENT_NO_FLOAT)
		{
			var x = KBEngine.reader.readInt32.call(stream);
			var y = KBEngine.reader.readInt32.call(stream);
			var z = KBEngine.reader.readInt32.call(stream);
			var w = KBEngine.reader.readInt32.call(stream);
			return new KBEngine.Vector4(x, y, z, w);
		}
		else
		{
			var x = KBEngine.reader.readFloat.call(stream);
			var y = KBEngine.reader.readFloat.call(stream);
			var z = KBEngine.reader.readFloat.call(stream);
			var w = KBEngine.reader.readFloat.call(stream);
			return new KBEngine.Vector4(x, y, z, w);
		}
		
		return undefined;
	}
	
	this.addToStream = function(stream, v)
	{
		if(KBEngine.CLIENT_NO_FLOAT)
		{
			stream.writeInt32(v.x);
			stream.writeInt32(v.y);
			stream.writeInt32(v.z);
			stream.writeInt32(v.w);
		}
		else
		{
			stream.writeFloat(v.x);
			stream.writeFloat(v.y);		
			stream.writeFloat(v.z);
			stream.writeFloat(v.w);		
		}
	}
	
	this.parseDefaultValStr = function(v)
	{
		return new KBEngine.Vector4(0.0, 0.0, 0.0, 0.0);
	}
	
	this.isSameType = function(v)
	{
		if(! v instanceof KBEngine.Vector4)
		{
			return false;
		}
		
		return true;
	}
}

KBEngine.DATATYPE_PYTHON = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		return stream.readBlob();
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeBlob(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return new Uint8Array();
	}
	
	this.isSameType = function(v)
	{
		return false;
	}
}

KBEngine.DATATYPE_UNICODE = function()
{
	this.bind = function()
	{
	}

	this.createFromStream = function(stream)
	{
		return KBEngine.utf8ArrayToString(KBEngine.reader.readBlob.call(stream));
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeBlob(KBEngine.stringToUTF8Bytes(v));
	}
	
	this.parseDefaultValStr = function(v)
	{
		if(typeof(v) == "string")
			return v;
		
		return "";
	}
	
	this.isSameType = function(v)
	{
		return typeof(v) == "string";
	}
}

KBEngine.DATATYPE_ENTITYCALL = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		var cid = KBEngine.reader.readUint64.call(stream);
		var id = KBEngine.reader.readInt32.call(stream);
		var type = KBEngine.reader.readUint16.call(stream);
		var utype = KBEngine.reader.readUint16.call(stream);
	}
	
	this.addToStream = function(stream, v)
	{
		var cid = new KBEngine.UINT64(0, 0);
		var id = 0;
		var type = 0;
		var utype = 0;

		stream.writeUint64(cid);
		stream.writeInt32(id);
		stream.writeUint16(type);
		stream.writeUint16(utype);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return new Uint8Array();
	}
	
	this.isSameType = function(v)
	{
		return false;
	}
}

KBEngine.DATATYPE_BLOB = function()
{
	this.bind = function()
	{
	}
	
	this.createFromStream = function(stream)
	{
		var size = KBEngine.reader.readUint32.call(stream);
		var buf = new Uint8Array(stream.buffer, stream.rpos, size);
		stream.rpos += size;
		return buf;
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeBlob(v);
	}
	
	this.parseDefaultValStr = function(v)
	{
		return new Uint8Array();
	}
	
	this.isSameType = function(v)
	{
		return true;
	}
}

KBEngine.DATATYPE_ARRAY = function()
{
	this.type = null;
	
	this.bind = function()
	{
		if(typeof(this.type) == "number")
			this.type = KBEngine.datatypes[this.type];
	}
	
	this.createFromStream = function(stream)
	{
		var size = stream.readUint32();
		var datas = [];
		
		while(size > 0)
		{
			size--;
			datas.push(this.type.createFromStream(stream));
		};
		
		return datas;
	}
	
	this.addToStream = function(stream, v)
	{
		stream.writeUint32(v.length);
		for(var i=0; i<v.length; i++)
		{
			this.type.addToStream(stream, v[i]);
		}
	}
	
	this.parseDefaultValStr = function(v)
	{
		return [];
	}
	
	this.isSameType = function(v)
	{
		for(var i=0; i<v.length; i++)
		{
			if(!this.type.isSameType(v[i]))
			{
				return false;
			}
		}
		
		return true;
	}
}

KBEngine.DATATYPE_FIXED_DICT = function()
{
	this.dicttype = {};
	this.implementedBy = null;
	
	this.bind = function()
	{
		for(var itemkey in this.dicttype)
		{
			var utype = this.dicttype[itemkey];
			
			if(typeof(this.dicttype[itemkey]) == "number")
				this.dicttype[itemkey] = KBEngine.datatypes[utype];
		}
	}
	
	this.createFromStream = function(stream)
	{
		var datas = {};
		for(var itemkey in this.dicttype)
		{
			datas[itemkey] = this.dicttype[itemkey].createFromStream(stream);
		}
		
		return datas;
	}
	
	this.addToStream = function(stream, v)
	{
		for(var itemkey in this.dicttype)
		{
			this.dicttype[itemkey].addToStream(stream, v[itemkey]);
		}
	}
	
	this.parseDefaultValStr = function(v)
	{
		return {};
	}
	
	this.isSameType = function(v)
	{
		for(var itemkey in this.dicttype)
		{
			if(!this.dicttype[itemkey].isSameType(v[itemkey]))
			{
				return false;
			}
		}
		
		return true;
	}
}

KBEngine.datatypes["UINT8"]		= new KBEngine.DATATYPE_UINT8();
KBEngine.datatypes["UINT16"]	= new KBEngine.DATATYPE_UINT16();
KBEngine.datatypes["UINT32"]	= new KBEngine.DATATYPE_UINT32();
KBEngine.datatypes["UINT64"]	= new KBEngine.DATATYPE_UINT64();

KBEngine.datatypes["INT8"]		= new KBEngine.DATATYPE_INT8();
KBEngine.datatypes["INT16"]		= new KBEngine.DATATYPE_INT16();
KBEngine.datatypes["INT32"]		= new KBEngine.DATATYPE_INT32();
KBEngine.datatypes["INT64"]		= new KBEngine.DATATYPE_INT64();

KBEngine.datatypes["FLOAT"]		= new KBEngine.DATATYPE_FLOAT();
KBEngine.datatypes["DOUBLE"]	= new KBEngine.DATATYPE_DOUBLE();

KBEngine.datatypes["STRING"]	= new KBEngine.DATATYPE_STRING();
KBEngine.datatypes["VECTOR2"]	= new KBEngine.DATATYPE_VECTOR2;
KBEngine.datatypes["VECTOR3"]	= new KBEngine.DATATYPE_VECTOR3;
KBEngine.datatypes["VECTOR4"]	= new KBEngine.DATATYPE_VECTOR4;
KBEngine.datatypes["PYTHON"]	= new KBEngine.DATATYPE_PYTHON();
KBEngine.datatypes["UNICODE"]	= new KBEngine.DATATYPE_UNICODE();
KBEngine.datatypes["ENTITYCALL"]= new KBEngine.DATATYPE_ENTITYCALL();
KBEngine.datatypes["BLOB"]		= new KBEngine.DATATYPE_BLOB();

/*-----------------------------------------------------------------------------------------
												KBEngine args
-----------------------------------------------------------------------------------------*/
KBEngine.KBEngineArgs = function()
{
	this.ip = "127.0.0.1";
	this.port = 9999;
	this.updateHZ = 100;
	this.serverHeartbeatTick = 15;

	// Reference: http://kbengine.github.io/docs/programming/clientsdkprogramming.html, client types
	this.clientType = 5;

	// 在Entity初始化时是否触发属性的set_*事件(callPropertysSetMethods)
	this.isOnInitCallPropertysSetMethods = true;

	// 是否用wss, 默认使用ws
	this.isWss = false;

	// 浏览器可通过同一个WSS代理前缀按服务端端口连接LoginApp/BaseApp。
	// 留空时完全保留原有的 ws(s)://ip:port 地址规则。
	this.wssProxyBaseURL = "";
	this.wssProxyAllowedPorts = [];

	this.defBaseAppIP = "" //自定义外部BaseappID
}

/*-----------------------------------------------------------------------------------------
												KBEngine app
-----------------------------------------------------------------------------------------*/
KBEngine.EventTypes =
{
	// Create new account.
	// <para> param1(string): accountName</para>
	// <para> param2(string): password</para>
	// <para> param3(bytes): datas // Datas by user defined. Data will be recorded into the KBE account database, you can access the datas through the script layer. If you use third-party account system, datas will be submitted to the third-party system.</para>
	createAccount : "createAccount",

	// Login to server.
	// <para> param1(string): accountName</para>
	// <para> param2(string): password</para>
	// <para> param3(bytes): datas // Datas by user defined. Data will be recorded into the KBE account database, you can access the datas through the script layer. If you use third-party account system, datas will be submitted to the third-party system.</para>
	login : "login",

	// Logout to baseapp, called when exiting the client.	
	logout : "logout",

	// Relogin to baseapp.
	reloginBaseapp : "reloginBaseapp",

	// Request server binding account Email.
	// <para> param1(string): emailAddress</para>
	bindAccountEmail : "bindAccountEmail",

	// Request to set up a new password for the account. Note: account must be online.
	// <para> param1(string): old_password</para>
	// <para> param2(string): new_password</para>
	newPassword : "newPassword",

	// ------------------------------------连接相关------------------------------------

	// Kicked of the current server.
	// <para> param1(uint16): retcode. // server_errors</para>
	onKicked : "onKicked",

	// Disconnected from the server.
	onDisconnected : "onDisconnected",

	// Status of connection server.
	// <para> param1(bool): success or fail</para>
	onConnectionState : "onConnectionState",

	// ------------------------------------logon相关------------------------------------

	// Create account feedback results.
	// <para> param1(uint16): retcode. // server_errors</para>
	// <para> param2(bytes): datas. // If you use third-party account system, the system may fill some of the third-party additional datas. </para>
	onCreateAccountResult : "onCreateAccountResult",

	// Engine version mismatch.
	// <para> param1(string): clientVersion
	// <para> param2(string): serverVersion
	onVersionNotMatch : "onVersionNotMatch",

	// script version mismatch.
    // <para> param1(string): clientScriptVersion
    // <para> param2(string): serverScriptVersion
	onScriptVersionNotMatch : "onScriptVersionNotMatch",

	// Login failed.
    // <para> param1(uint16): retcode. // server_errors</para>
	onLoginFailed : "onLoginFailed",

	// Login to baseapp.
	onLoginBaseapp : "onLoginBaseapp",

	// Login baseapp failed.
    // <para> param1(uint16): retcode. // server_errors</para>
	onLoginBaseappFailed : "onLoginBaseappFailed",

	// Relogin to baseapp.
	onReloginBaseapp : "onReloginBaseapp",

	// Relogin baseapp success.
	onReloginBaseappSuccessfully : "onReloginBaseappSuccessfully",

	// Relogin baseapp failed.
    // <para> param1(uint16): retcode. // server_errors</para>
	onReloginBaseappFailed : "onReloginBaseappFailed",

	// ------------------------------------实体cell相关事件------------------------------------

	// Entity enter the client-world.
    // <para> param1: Entity</para>
	onEnterWorld : "onEnterWorld",

	// Entity leave the client-world.
    // <para> param1: Entity</para>
	onLeaveWorld : "onLeaveWorld",

	// Player enter the new space.
    // <para> param1: Entity</para>
	onEnterSpace : "onEnterSpace",

	// Player leave the space.
    // <para> param1: Entity</para>
	onLeaveSpace : "onLeaveSpace",

	// Sets the current position of the entity.
	// <para> param1: Entity</para>
	set_position : "set_position",

	// Sets the current direction of the entity.
	// <para> param1: Entity</para>
	set_direction : "set_direction",

	// The entity position is updated, you can smooth the moving entity to new location.
	// <para> param1: Entity</para>
	updatePosition : "updatePosition",

	// The current space is specified by the geometry mapping.
	// Popular said is to load the specified Map Resources.
	// <para> param1(string): resPath</para>
	addSpaceGeometryMapping : "addSpaceGeometryMapping",

	// Server spaceData set data.
	// <para> param1(int32): spaceID</para>
	// <para> param2(string): key</para>
	// <para> param3(string): value</para>
	onSetSpaceData : "onSetSpaceData",

	// Start downloading data.
	// <para> param1(int32): rspaceID</para>
	// <para> param2(string): key</para>
	onDelSpaceData : "onDelSpaceData",

	// Triggered when the entity is controlled or out of control.
	// <para> param1: Entity</para>
	// <para> param2(bool): isControlled</para>
	onControlled : "onControlled",

	// Lose controlled entity.
	// <para> param1: Entity</para>
	onLoseControlledEntity : "onLoseControlledEntity",

	// ------------------------------------数据下载相关------------------------------------

	// Start downloading data.
	// <para> param1(uint16): resouce id</para>
	// <para> param2(uint32): data size</para>
	// <para> param3(string): description</para>
	onStreamDataStarted : "onStreamDataStarted",

	// Receive data.
	// <para> param1(uint16): resouce id</para>
	// <para> param2(bytes): datas</para>
	onStreamDataRecv : "onStreamDataRecv",

	// The downloaded data is completed.
	// <para> param1(uint16): resouce id</para>
	onStreamDataCompleted : "onStreamDataCompleted",
}

KBEngine.KBEngineApp = function(kbengineArgs)
{
	console.assert(KBEngine.app == null || KBEngine.app == undefined, "Assertion of KBEngine.app not is null");
	
	KBEngine.app = this;
	
	this.args = kbengineArgs;
	
	this.username = "testhtml51";
	this.password = "123456";
	this.clientdatas = "";
	this.encryptedKey = "";
	
	this.loginappMessageImported = false;
	this.baseappMessageImported = false;
	this.serverErrorsDescrImported = false;
	this.entitydefImported = false;
	
	KBEngine.getSingleton = function()
	{
		console.assert(KBEngine.app != undefined, "KBEngineApp is null");
		return KBEngine.app;
	}

	// 描述服务端返回的错误信息
	KBEngine.ServerErr = function()
	{
		this.name = "";
		this.descr = "";
		this.id = 0;
	}

	this.serverErrs = {};
		
	// 登录loginapp的地址
	this.ip = this.args.ip;
	this.port = this.args.port;
	this.isWss = this.args.isWss;
	this.protocol = this.isWss ? "wss://" : "ws://";
	this.wssProxyBaseURL = this.args.wssProxyBaseURL || "";
	this.wssProxyAllowedPorts = this.args.wssProxyAllowedPorts || [];
	
	// 服务端分配的baseapp地址
	this.baseappIP = "";
	this.baseappPort = 0;


	//自定义的baseapp地址
	this.defBaseAppIP = this.args.defBaseAppIP;

	this.currMsgID = 0;
	this.currMsgCount = 0;
	this.currMsgLen = 0;
	
	KBEngine.FragmentDataTypes = 
	{
		FRAGMENT_DATA_UNKNOW : 0,
		FRAGMENT_DATA_MESSAGE_ID : 1,
		FRAGMENT_DATA_MESSAGE_LENGTH : 2,
		FRAGMENT_DATA_MESSAGE_LENGTH1 : 3,
		FRAGMENT_DATA_MESSAGE_BODY : 4
	};

	this.fragmentStream = null;
	this.fragmentDatasFlag = KBEngine.FragmentDataTypes.FRAGMENT_DATA_UNKNOW;
	this.fragmentDatasRemain = 0;

	this.resetSocket = function()
	{
		try
		{  
			if(KBEngine.app.socket != undefined && KBEngine.app.socket != null)
			{
				var sock = KBEngine.app.socket;
				
				sock.onopen = undefined;
				sock.onerror = undefined;
				sock.onmessage = undefined;
				sock.onclose = undefined;
				KBEngine.app.socket = null;
				sock.close();
			}
		}
		catch(e)
		{ 
		}
	}
	
	this.reset = function()
	{
		if(KBEngine.app.entities != undefined && KBEngine.app.entities != null)
		{
			KBEngine.app.clearEntities(true);
		}
		
		KBEngine.app.resetSocket();
		
		KBEngine.app.currserver = "loginapp";
		KBEngine.app.currstate = "create";
		KBEngine.app.currconnect = "loginapp";

		// 扩展数据
		KBEngine.app.serverdatas = "";
		
		// 版本信息
		KBEngine.app.serverVersion = "";
		KBEngine.app.serverScriptVersion = "";
		KBEngine.app.serverProtocolMD5 = "";
		KBEngine.app.serverEntityDefMD5 = "";
		KBEngine.app.clientVersion = "1.3.12";//"1.2.7";
		KBEngine.app.clientScriptVersion = "0.1.0";
		
		// player的相关信息
		KBEngine.app.entity_uuid = null;
		KBEngine.app.entity_id = 0;
		KBEngine.app.entity_type = "";

		// 这个参数的选择必须与kbengine_defs.xml::cellapp/aliasEntityID的参数保持一致
		KBEngine.app.useAliasEntityID = true;

		// 当前玩家最后一次同步到服务端的位置与朝向与服务端最后一次同步过来的位置
		KBEngine.app.entityServerPos = new KBEngine.Vector3(0.0, 0.0, 0.0);
		
		// 客户端所有的实体
		KBEngine.app.entities = {};
		KBEngine.app.entityIDAliasIDList = [];
		KBEngine.app.controlledEntities = [];

		// 空间的信息
		KBEngine.app.spacedata = {};
		KBEngine.app.spaceID = 0;
		KBEngine.app.spaceResPath = "";
		KBEngine.app.isLoadedGeometry = false;
		
		var dateObject = new Date();
		KBEngine.app.lastTickTime = dateObject.getTime();
		KBEngine.app.lastTickCBTime = dateObject.getTime();
		
		KBEngine.mappingDataType();
		
		// 当前组件类别， 配套服务端体系
		KBEngine.app.component = "client";
	}

	this.installEvents = function()
	{
		KBEngine.Event.register(KBEngine.EventTypes.createAccount, KBEngine.app, "createAccount");
		KBEngine.Event.register(KBEngine.EventTypes.login, KBEngine.app, "login");
		KBEngine.Event.register(KBEngine.EventTypes.logout, KBEngine.app, "logout");
		KBEngine.Event.register(KBEngine.EventTypes.reloginBaseapp, KBEngine.app, "reloginBaseapp");
		KBEngine.Event.register(KBEngine.EventTypes.bindAccountEmail, KBEngine.app, "bindAccountEmail");
		KBEngine.Event.register(KBEngine.EventTypes.newPassword, KBEngine.app, "newPassword");
	}

	this.uninstallEvents = function()
	{
		KBEngine.Event.deregister(KBEngine.EventTypes.createAccount, KBEngine.app);
		KBEngine.Event.deregister(KBEngine.EventTypes.login, KBEngine.app);
		KBEngine.Event.deregister(KBEngine.EventTypes.logout, KBEngine.app);
		KBEngine.Event.deregister(KBEngine.EventTypes.reloginBaseapp, KBEngine.app);
		KBEngine.Event.deregister(KBEngine.EventTypes.bindAccountEmail, KBEngine.app);
		KBEngine.Event.deregister(KBEngine.EventTypes.newPassword, KBEngine.app);
	}
	
	this.hello = function()
	{  
		var bundle = new KBEngine.Bundle();
		
		if(KBEngine.app.currserver == "loginapp")
			bundle.newMessage(KBEngine.messages.Loginapp_hello);
		else
			bundle.newMessage(KBEngine.messages.Baseapp_hello);
		
		bundle.writeString(KBEngine.app.clientVersion);
		bundle.writeString(KBEngine.app.clientScriptVersion);
		bundle.writeBlob(KBEngine.app.encryptedKey);
		bundle.send(KBEngine.app);
	}

	this.player = function()
	{
		return KBEngine.app.entities[KBEngine.app.entity_id];
	}

	this.findEntity = function(entityID)
	{
		return KBEngine.app.entities[entityID];
	}
		
	this.connect = function(addr)
	{
		console.assert(KBEngine.app.socket == null, "Assertion of socket not is null");

		if(!addr)
		{
			KBEngine.ERROR_MSG('WebSocket init error: server address is empty!');
			KBEngine.Event.fire(KBEngine.EventTypes.onConnectionState, false);
			return false;
		}
		
		try
		{  
			KBEngine.app.socket = KBEngine.__createSocket(addr);  
		}
		catch(e)
		{  
			KBEngine.ERROR_MSG('WebSocket init error(' + e.toString() + ')!'); 
			KBEngine.Event.fire(KBEngine.EventTypes.onConnectionState, false);
			return false;
		}
		
		KBEngine.app.socket.binaryType = "arraybuffer";
		KBEngine.app.socket.onopen = KBEngine.app.onopen;  
		KBEngine.app.socket.onerror = KBEngine.app.onerror_before_onopen;  
		KBEngine.app.socket.onmessage = KBEngine.app.onmessage;  
		KBEngine.app.socket.onclose = KBEngine.app.onclose;
		return true;
	}

	this.disconnect = function()
	{
		KBEngine.app.resetSocket();
	}
	
	this.onopen = function()
	{  
		KBEngine.INFO_MSG('connect success!');
		KBEngine.app.socket.onerror = KBEngine.app.onerror_after_onopen;
		KBEngine.Event.fire(KBEngine.EventTypes.onConnectionState, true);
	}

	this.onerror_before_onopen = function(evt)
	{  
		KBEngine.ERROR_MSG('onerror_before_onopen error:' + evt.data);
		KBEngine.app.resetSocket();
		KBEngine.Event.fire(KBEngine.EventTypes.onConnectionState, false);
	}
	
	this.onerror_after_onopen = function(evt)
	{
		KBEngine.ERROR_MSG('onerror_after_onopen error:' + evt.data);
		KBEngine.app.resetSocket();
		KBEngine.Event.fire(KBEngine.EventTypes.onDisconnected);
	}
	
	this.onmessage = function(msg)
	{ 
		var stream = new KBEngine.MemoryStream(msg.data);
		stream.wpos = msg.data.byteLength;
		var app =  KBEngine.app;
		var FragmentDataTypes = KBEngine.FragmentDataTypes;

		while(stream.length() > 0 || app.fragmentStream != null)
		{
			if(app.fragmentDatasFlag == FragmentDataTypes.FRAGMENT_DATA_UNKNOW)
			{
				if(app.currMsgID == 0)
				{
					if(KBEngine.MESSAGE_ID_LENGTH > 1 && stream.length() < KBEngine.MESSAGE_ID_LENGTH)
					{
						app.writeFragmentMessage(FragmentDataTypes.FRAGMENT_DATA_MESSAGE_ID, stream, KBEngine.MESSAGE_ID_LENGTH);
						break;
					}

					app.currMsgID = stream.readUint16();
				}
					
				if (KBEngine.__DIAG_NET)
				{
					var _cm = KBEngine.clientmessages[app.currMsgID];
					console.log("[接收] server=" + app.currserver +
								" msgId=" + app.currMsgID +
								" name=" + (_cm ? _cm.name : "?"));
				}
				
				var msgHandler = KBEngine.clientmessages[app.currMsgID];
				
				if(!msgHandler)
				{
					app.currMsgID = 0;
					app.currMsgLen = 0;
					KBEngine.ERROR_MSG("KBEngineApp::onmessage[" + app.currserver + "]: not found msg(" + app.currMsgID + ")!");
					break;
				}

				if(app.currMsgLen == 0)
				{
					var msglen = msgHandler.length;
					if(msglen == -1)
					{
						if(stream.length() < KBEngine.MESSAGE_LENGTH_LENGTH)
						{
							app.writeFragmentMessage(FragmentDataTypes.FRAGMENT_DATA_MESSAGE_LENGTH, stream, KBEngine.MESSAGE_LENGTH_LENGTH);
							break;
						}
						else
						{
							msglen = stream.readUint16();
							app.currMsgLen = msglen;

							// 扩展长度
							if(msglen == KBEngine.MESSAGE_MAX_SIZE)
							{
								if(stream.length() < KBEngine.MESSAGE_LENGTH1_LENGTH)
								{
									app.writeFragmentMessage(FragmentDataTypes.FRAGMENT_DATA_MESSAGE_LENGTH1, stream, KBEngine.MESSAGE_LENGTH1_LENGTH);
									break;
								}

								app.currMsgLen = stream.readUint32();
							}
						}
					}
					else
					{
						app.currMsgLen = msglen;
					}
				}

				if(app.fragmentStream != null && app.fragmentStream.length() >= app.currMsgLen)
				{
					msgHandler.handleMessage(app.fragmentStream);
					app.fragmentStream = null;
				}
				else if(stream.length() < app.currMsgLen && stream.length() > 0)
				{
					app.writeFragmentMessage(FragmentDataTypes.FRAGMENT_DATA_MESSAGE_BODY, stream, app.currMsgLen);
					break;
				}
				else
				{
					var wpos = stream.wpos;
					var rpos = stream.rpos + msglen;
					stream.wpos = rpos;
					msgHandler.handleMessage(stream);
					stream.wpos = wpos;
					stream.rpos = rpos;
				}

				app.currMsgID = 0;
				app.currMsgLen = 0;
				app.fragmentStream = null;
			}
			else
			{
				if(app.mergeFragmentMessage(stream))
					break;
			}
		}
	}  

	this.writeFragmentMessage = function(FragmentDataType, stream, datasize)
	{
		if(!(stream instanceof KBEngine.MemoryStream))
		{
			KBEngine.ERROR_MSG("writeFragmentMessage(): stream must be MemoryStream instances!");
			return;
		}

		var app = KBEngine.app;
		var opsize = stream.length();
		
		app.fragmentDatasRemain = datasize - opsize;
		app.fragmentDatasFlag = FragmentDataType;
		app.fragmentStream = stream;
	}

	this.mergeFragmentMessage = function(stream)
	{
		if(!(stream instanceof KBEngine.MemoryStream))
		{
			KBEngine.ERROR_MSG("mergeFragmentMessage(): stream must be MemoryStream instances!");
			return false;
		}

		var opsize = stream.length();
		if(opsize == 0)
			return false;

		var app = KBEngine.app;
		var fragmentStream = app.fragmentStream;
		console.assert(fragmentStream != null);

		if(opsize >= app.fragmentDatasRemain)
		{
			var FragmentDataTypes = KBEngine.FragmentDataTypes;
			fragmentStream.append(stream, stream.rpos, app.fragmentDatasRemain);

			switch(app.fragmentDatasFlag)
			{
				case FragmentDataTypes.FRAGMENT_DATA_MESSAGE_ID:
					app.currMsgID = fragmentStream.readUint16();
					app.fragmentStream = null;
					break;

				case FragmentDataTypes.FRAGMENT_DATA_MESSAGE_LENGTH:
					app.currMsgLen = fragmentStream.readUint16();
					app.fragmentStream = null;
					break;

				case FragmentDataTypes.FRAGMENT_DATA_MESSAGE_LENGTH1:
					app.currMsgLen = fragmentStream.readUint32();
					app.fragmentStream = null;
					break;

				case FragmentDataTypes.FRAGMENT_DATA_MESSAGE_BODY:
				default:
					break;
			}

			stream.rpos += app.fragmentDatasRemain;
			app.fragmentDatasFlag = FragmentDataTypes.FRAGMENT_DATA_UNKNOW;
			app.fragmentDatasRemain = 0;
			return false;
		}
		else
		{
			fragmentStream.append(stream, stream.rpos, opsize);
			app.fragmentDatasRemain -= opsize;
			stream.done();
			return true;
		}
	}

	this.onclose = function(evt)
	{  
		// 打印 close code / reason：1000=正常关闭，1006=异常断开（服务端崩溃或网络中断），
		// 其它值通常代表服务端主动关闭。排查握手失败时这是关键信息。
		if (evt != null && evt != undefined)
		{
			KBEngine.INFO_MSG('connect close:' + KBEngine.app.currserver +
				' code=' + evt.code + ' reason=' + (evt.reason || '') + ' wasClean=' + evt.wasClean);
		}
		else
		{
			KBEngine.INFO_MSG('connect close:' + KBEngine.app.currserver);
		}

		if(KBEngine.app.currconnect != KBEngine.app.currserver)
			return;

		KBEngine.app.resetSocket();
		KBEngine.Event.fire(KBEngine.EventTypes.onDisconnected);
		//if(KBEngine.app.currserver != "loginapp")
		//	KBEngine.app.reset();
	}

	this.send = function(msg)
	{
		try
		{
			if (KBEngine.__DIAG_NET)
			{
				try
				{
					var _b = new Uint8Array(msg);
					var _mid = (_b[1] << 8) | _b[0];
					// 发送方向优先按当前 server 分表查（请求消息），
					// 否则 msgId 8 会命中文档里的 Client_onReloginBaseappFailed，显示错名。
					var _srv = KBEngine.app.currserver;
					var _m = (KBEngine.messages[_srv] && KBEngine.messages[_srv][_mid]) ||
							 (KBEngine.clientmessages && KBEngine.clientmessages[_mid]);
					console.log("[发送] server=" + KBEngine.app.currserver +
								" msgId=" + _mid +
								" name=" + (_m ? _m.name : "?") +
								" bytes=" + _b.length);
				}
				catch (e) {}
			}
			KBEngine.app.socket.send(msg);
		}
		catch(e)
		{
			KBEngine.INFO_MSG('KBEngine::socket error()');
		}
	}

	this.close = function() {
		KBEngine.INFO_MSG('KBEngine::close()');
		KBEngine.app.socket.close();  
		KBEngine.app.reset();
	}
	
	this.update = function()
	{
		if(KBEngine.app.socket == null)
			return;

		var dateObject = new Date();
		if((dateObject.getTime() - KBEngine.app.lastTickTime) / 1000 > (KBEngine.app.args.serverHeartbeatTick / 2))
		{
			// 如果心跳回调接收时间小于心跳发送时间，说明没有收到回调
			// 此时应该通知客户端掉线了
			if(KBEngine.app.lastTickCBTime < KBEngine.app.lastTickTime)
			{
				KBEngine.ERROR_MSG("sendTick: Receive appTick timeout!");
				KBEngine.app.socket.close();  
			}
			
			if(KBEngine.app.currserver == "loginapp")
			{
				if(KBEngine.messages.Loginapp_onClientActiveTick != undefined)
				{
					var bundle = new KBEngine.Bundle();
					bundle.newMessage(KBEngine.messages.Loginapp_onClientActiveTick);
					bundle.send(KBEngine.app);
				}
			}
			else
			{
				if(KBEngine.messages.Baseapp_onClientActiveTick != undefined)
				{
					var bundle = new KBEngine.Bundle();
					bundle.newMessage(KBEngine.messages.Baseapp_onClientActiveTick);
					bundle.send(KBEngine.app);
				}
			}
			
			KBEngine.app.lastTickTime = dateObject.getTime();
		}
		
		KBEngine.app.updatePlayerToServer();
	}

	/*
		服务器心跳回调
	*/
	this.Client_onAppActiveTickCB = function()
	{
		var dateObject = new Date();
		KBEngine.app.lastTickCBTime = dateObject.getTime();
	}

	/*
		通过错误id得到错误描述
	*/
	this.serverErr = function(id)
	{
		var e = KBEngine.app.serverErrs[id];
		
		if(e == undefined)
		{
			return "";
		}

		return e.name + " [" + e.descr + "]";
	}

	this.serverErrDes = function(id)
	{
		var e = KBEngine.app.serverErrs[id];
		
		if(e == undefined)
		{
			return "";
		}

		return  e.descr;
	}

	/*
		服务端错误描述导入了
	*/
	this.Client_onImportServerErrorsDescr = function(stream)
	{
		var size = stream.readUint16();
		while(size > 0)
		{
			size -= 1;
			
			var e = new KBEngine.ServerErr();
			e.id = stream.readUint16();
			e.name = KBEngine.utf8ArrayToString(stream.readBlob());
			e.descr = KBEngine.utf8ArrayToString(stream.readBlob());
			
			KBEngine.app.serverErrs[e.id] = e;
				
			KBEngine.INFO_MSG("Client_onImportServerErrorsDescr: id=" + e.id + ", name=" + e.name + ", descr=" + e.descr);
		}
	}
		
	this.onOpenLoginapp_login = function()
	{  
		KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_login: successfully!");
		KBEngine.Event.fire(KBEngine.EventTypes.onConnectionState, true);
		
		KBEngine.app.currserver = "loginapp";
		KBEngine.app.currstate = "login";
		
		// 静态协议表：连接建立时装载（幂等），装载成功后跳过 importClientMessages
		KBEngine.__initStaticProtocol();
		
		if(!KBEngine.app.loginappMessageImported && !KBEngine.__staticReady)
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Loginapp_importClientMessages);
			bundle.send(KBEngine.app);
			KBEngine.app.socket.onmessage = KBEngine.app.Client_onImportClientMessages;  
			KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_login: start importClientMessages ...");
			KBEngine.Event.fire("Loginapp_importClientMessages");
		}
		else
		{
			// 消息定义已在本次会话导入过（或静态表已装载），直接进入后续流程。
			// 注意：loginappMessageImported 在 reset() 后不会清零，二次登录/断线重连也会走到这里；
			// 此时若 __staticReady=false，说明协议是首次连接时由服务器动态下发并导入的，不是静态表。
			KBEngine.app.loginappMessageImported = true;
			KBEngine.app.socket.onmessage = KBEngine.app.onmessage;
			if(KBEngine.__staticReady)
				KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_login: 使用静态协议表，跳过 importClientMessages");
			else
				KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_login: 协议消息已由服务器动态下发并导入过，跳过重复 importClientMessages（静态协议表未启用）");
			KBEngine.app.onImportClientMessagesCompleted();
		}
	}
	
	this.onOpenLoginapp_createAccount = function()
	{  
		KBEngine.Event.fire(KBEngine.EventTypes.onConnectionState, true);
		KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_createAccount: successfully!");
		KBEngine.app.currserver = "loginapp";
		KBEngine.app.currstate = "createAccount";
		
		KBEngine.__initStaticProtocol();
		
		if(!KBEngine.app.loginappMessageImported && !KBEngine.__staticReady)
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Loginapp_importClientMessages);
			bundle.send(KBEngine.app);
			KBEngine.app.socket.onmessage = KBEngine.app.Client_onImportClientMessages;  
			KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_createAccount: start importClientMessages ...");
			KBEngine.Event.fire("Loginapp_importClientMessages");
		}
		else
		{
			KBEngine.app.loginappMessageImported = true;
			KBEngine.app.socket.onmessage = KBEngine.app.onmessage;
			if(KBEngine.__staticReady)
				KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_createAccount: 使用静态协议表，跳过 importClientMessages");
			else
				KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_createAccount: 协议消息已由服务器动态下发并导入过，跳过重复 importClientMessages（静态协议表未启用）");
			KBEngine.app.onImportClientMessagesCompleted();
		}
	}
	
	this.onImportClientMessagesCompleted = function()
	{
		KBEngine.INFO_MSG("KBEngineApp::onImportClientMessagesCompleted: successfully!");
		KBEngine.app.socket.onmessage = KBEngine.app.onmessage; 
		KBEngine.app.hello();
		
		if(KBEngine.app.currserver == "loginapp")
		{
			if(!KBEngine.app.serverErrorsDescrImported)
			{
				KBEngine.INFO_MSG("KBEngine::onImportClientMessagesCompleted(): send importServerErrorsDescr!");
				KBEngine.app.serverErrorsDescrImported = true;
				var bundle = new KBEngine.Bundle();
				bundle.newMessage(KBEngine.messages.Loginapp_importServerErrorsDescr);
				bundle.send(KBEngine.app);
			}
							
			if(KBEngine.app.currstate == "login")
				KBEngine.app.login_loginapp(false);
			else if(KBEngine.app.currstate == "resetpassword")
				KBEngine.app.resetpassword_loginapp(false);
			else
				KBEngine.app.createAccount_loginapp(false);
			
			KBEngine.app.loginappMessageImported = true;
		}
		else
		{
			KBEngine.app.baseappMessageImported = true;
			
			if(!KBEngine.app.entitydefImported && !KBEngine.__staticReady)
			{
				KBEngine.INFO_MSG("KBEngineApp::onImportClientMessagesCompleted: start importEntityDef ...");
				var bundle = new KBEngine.Bundle();
				bundle.newMessage(KBEngine.messages.Baseapp_importClientEntityDef);
				bundle.send(KBEngine.app);
				KBEngine.Event.fire("Baseapp_importClientEntityDef");
			}
			else
			{
				KBEngine.app.entitydefImported = true;
				if(KBEngine.__staticReady)
					KBEngine.INFO_MSG("KBEngineApp::onImportClientMessagesCompleted: 使用静态协议表，跳过 importClientEntityDef");
				else
					KBEngine.INFO_MSG("KBEngineApp::onImportClientMessagesCompleted: 实体定义已由服务器动态下发并导入过，跳过重复 importClientEntityDef（静态协议表未启用）");
				KBEngine.app.onImportEntityDefCompleted();
			}
		}
	}

	this.createDataTypeFromStreams = function(stream, canprint)
	{
		var aliassize = stream.readUint16();
		// 记录服务端实际下发的别名数量，供协议表导出核对
		// （运行时 datatypes 里可能有 SDK 未实现的类型，两者数量会不一致）
		KBEngine.app.rawAliasCount = aliassize;
		KBEngine.app.rawAliases = [];
		KBEngine.INFO_MSG("KBEngineApp::createDataTypeFromStreams: importAlias(size=" + aliassize + ")!");
		
		while(aliassize > 0)
		{
			aliassize--;
			KBEngine.app.createDataTypeFromStream(stream, canprint);
		};	
		
		for(var datatype in KBEngine.datatypes)
		{
			if(KBEngine.datatypes[datatype] != undefined)
			{
				KBEngine.datatypes[datatype].bind();
			}
		}
	}

	this.createDataTypeFromStream = function(stream, canprint)
	{
		var utype = stream.readUint16();
		var name = stream.readString();
		var valname = stream.readString();
		
		/* 有一些匿名类型，我们需要提供一个唯一名称放到datatypes中
			如：
			<onRemoveAccount>
				<Arg>	ARRAY <of> INT8 </of>		</Arg>
			</onRemoveAccount>				
		*/
		if(valname.length == 0)
			valname = "Null_" + utype;
			
		// 原始别名记录：utype / name / valname，解析阶段直读
		if (!KBEngine.app.rawAliases) KBEngine.app.rawAliases = [];
		KBEngine.app.rawAliases.push({ utype: utype, name: name, valname: valname });

		if(canprint)
			KBEngine.INFO_MSG("KBEngineApp::Client_onImportClientEntityDef: importAlias(" + name + ":" + valname + ")!");
		
		if(name == "FIXED_DICT")
		{
			var datatype = new KBEngine.DATATYPE_FIXED_DICT();
			var keysize = stream.readUint8();
			datatype.implementedBy = stream.readString();
			// 原始字段顺序与类型 UID：bind() 会把 dicttype 的值换成对象，
			// 这里先抄一份原始 UID，供协议表导出使用。
			datatype.rawFieldNames = [];
			datatype.rawFieldUids = [];
				
			while(keysize > 0)
			{
				keysize--;
				
				var keyname = stream.readString();
				var keyutype = stream.readUint16();
				datatype.dicttype[keyname] = keyutype;
				datatype.rawFieldNames.push(keyname);
				datatype.rawFieldUids.push(keyutype);
			};
			
			KBEngine.datatypes[valname] = datatype;
		}
		else if(name == "ARRAY")
		{
			var uitemtype = stream.readUint16();
			var datatype = new KBEngine.DATATYPE_ARRAY();
			datatype.type = uitemtype;
			// 同理，bind() 会把 type 换成对象
			datatype.rawElementUid = uitemtype;
			KBEngine.datatypes[valname] = datatype;
		}
		else
		{
			KBEngine.datatypes[valname] = KBEngine.datatypes[name];
		}

		KBEngine.datatypes[utype] = KBEngine.datatypes[valname];
		
		// 将用户自定义的类型补充到映射表中
		KBEngine.datatype2id[valname] = utype;
	}
	
	this.Client_onImportClientEntityDef = function(stream)
	{
		KBEngine.app.createDataTypeFromStreams(stream, true);
		
		while(stream.length() > 0)
		{
			var scriptmodule_name = stream.readString();
			var scriptUtype = stream.readUint16();
			var propertysize = stream.readUint16();
			var methodsize = stream.readUint16();
			var base_methodsize = stream.readUint16();
			var cell_methodsize = stream.readUint16();
			
			KBEngine.INFO_MSG("KBEngineApp::Client_onImportClientEntityDef: import(" + scriptmodule_name + "), propertys(" + propertysize + "), " +
					"clientMethods(" + methodsize + "), baseMethods(" + base_methodsize + "), cellMethods(" + cell_methodsize + ")!");
			
			KBEngine.moduledefs[scriptmodule_name] = {};
			var currModuleDefs = KBEngine.moduledefs[scriptmodule_name];
			currModuleDefs["name"] = scriptmodule_name;
			currModuleDefs["propertys"] = {};
			currModuleDefs["methods"] = {};
			currModuleDefs["base_methods"] = {};
			currModuleDefs["cell_methods"] = {};
			KBEngine.moduledefs[scriptUtype] = currModuleDefs;
			
			var self_propertys = currModuleDefs["propertys"];
			var self_methods = currModuleDefs["methods"];
			var self_base_methods = currModuleDefs["base_methods"];
			var self_cell_methods = currModuleDefs["cell_methods"];
			
			var Class = KBEngine[scriptmodule_name];
			
			while(propertysize > 0)
			{
				propertysize--;
				
				var properUtype = stream.readUint16();
				var properFlags = stream.readUint32();
				var aliasID = stream.readInt16();
				var name = stream.readString();
				var defaultValStr = stream.readString();
				var propertyTypeUid = stream.readUint16();
				var utype = KBEngine.datatypes[propertyTypeUid];
				var setmethod = null;
				
				if(Class != undefined)
				{
					setmethod = Class.prototype["set_" + name];
					if(setmethod == undefined)
						setmethod = null;
				}
				
				var savedata = [properUtype, aliasID, name, defaultValStr, utype, setmethod, properFlags, propertyTypeUid];
				self_propertys[name] = savedata;
				
				if(aliasID != -1)
				{
					self_propertys[aliasID] = savedata;
					currModuleDefs["usePropertyDescrAlias"] = true;
				}
				else
				{
					self_propertys[properUtype] = savedata;
					currModuleDefs["usePropertyDescrAlias"] = false;
				}
				
				KBEngine.INFO_MSG("KBEngineApp::Client_onImportClientEntityDef: add(" + scriptmodule_name + "), property(" + name + "/" + properUtype + ").");
			};
			
			while(methodsize > 0)
			{
				methodsize--;
				
				var methodUtype = stream.readUint16();
				var aliasID = stream.readInt16();
				var name = stream.readString();
				var argssize = stream.readUint8();
				var args = [];
				var argTypeUids = [];
				
				while(argssize > 0)
				{
					argssize--;
					// 原始参数类型 UID，解析阶段直读，原样保留
					var argUid = stream.readUint16();
					argTypeUids.push(argUid);
					args.push(KBEngine.datatypes[argUid]);
				};
				
				var savedata = [methodUtype, aliasID, name, args, argTypeUids];
				self_methods[name] = savedata;
				
				if(aliasID != -1)
				{
					self_methods[aliasID] = savedata;
					currModuleDefs["useMethodDescrAlias"] = true;
				}
				else
				{
					self_methods[methodUtype] = savedata;
					currModuleDefs["useMethodDescrAlias"] = false;
				}
				
				KBEngine.INFO_MSG("KBEngineApp::Client_onImportClientEntityDef: add(" + scriptmodule_name + "), method(" + name + ").");
			};

			while(base_methodsize > 0)
			{
				base_methodsize--;
				
				var methodUtype = stream.readUint16();
				var aliasID = stream.readInt16();
				var name = stream.readString();
				var argssize = stream.readUint8();
				var args = [];
				var argTypeUids = [];
				
				while(argssize > 0)
				{
					argssize--;
					var argUid = stream.readUint16();
					argTypeUids.push(argUid);
					args.push(KBEngine.datatypes[argUid]);
				};
				
				self_base_methods[name] = [methodUtype, aliasID, name, args, argTypeUids];
				KBEngine.INFO_MSG("KBEngineApp::Client_onImportClientEntityDef: add(" + scriptmodule_name + "), base_method(" + name + ").");
			};
			
			while(cell_methodsize > 0)
			{
				cell_methodsize--;
				
				var methodUtype = stream.readUint16();
				var aliasID = stream.readInt16();
				var name = stream.readString();
				var argssize = stream.readUint8();
				var args = [];
				var argTypeUids = [];
				
				while(argssize > 0)
				{
					argssize--;
					var argUid = stream.readUint16();
					argTypeUids.push(argUid);
					args.push(KBEngine.datatypes[argUid]);
				};
				
				self_cell_methods[name] = [methodUtype, aliasID, name, args, argTypeUids];
				KBEngine.INFO_MSG("KBEngineApp::Client_onImportClientEntityDef: add(" + scriptmodule_name + "), cell_method(" + name + ").");
			};
			
			var defmethod = KBEngine[scriptmodule_name];

			if(defmethod == undefined)
			{
				KBEngine.ERROR_MSG("KBEngineApp::Client_onImportClientEntityDef: module(" + scriptmodule_name + ") not found!");
			}
			
			for(var name in currModuleDefs.propertys)
			{
				var infos = currModuleDefs.propertys[name];
				var properUtype = infos[0];
				var aliasID = infos[1];
				var name = infos[2];
				var defaultValStr = infos[3];
				var utype = infos[4];

				if(defmethod != undefined)
					defmethod.prototype[name] = utype.parseDefaultValStr(defaultValStr);
			};

			for(var name in currModuleDefs.methods)
			{
				var infos = currModuleDefs.methods[name];
				var properUtype = infos[0];
				var aliasID = infos[1];
				var name = infos[2];
				var args = infos[3];
				
				if(defmethod != undefined && defmethod.prototype[name] == undefined)
				{
					KBEngine.WARNING_MSG(scriptmodule_name + ":: method(" + name + ") no implement!");
				}
			};
		}
		
		KBEngine.app.onImportEntityDefCompleted();
	}

	this.Client_onVersionNotMatch = function(stream)
	{
		KBEngine.app.serverVersion = stream.readString();
		KBEngine.ERROR_MSG("Client_onVersionNotMatch: verInfo=" + KBEngine.app.clientVersion + " not match(server: " + KBEngine.app.serverVersion + ")");
		KBEngine.Event.fire(KBEngine.EventTypes.onVersionNotMatch, KBEngine.app.clientVersion, KBEngine.app.serverVersion);
	}

	this.Client_onScriptVersionNotMatch = function(stream)
	{
		KBEngine.app.serverScriptVersion = stream.readString();
		KBEngine.ERROR_MSG("Client_onScriptVersionNotMatch: verInfo=" + KBEngine.app.clientScriptVersion + " not match(server: " + KBEngine.app.serverScriptVersion + ")");
		KBEngine.Event.fire(KBEngine.EventTypes.onScriptVersionNotMatch, KBEngine.app.clientScriptVersion, KBEngine.app.serverScriptVersion);
	}
	
	this.onImportEntityDefCompleted = function()
	{
		KBEngine.INFO_MSG("KBEngineApp::onImportEntityDefCompleted: successfully!");
		KBEngine.app.entitydefImported = true;
		KBEngine.app.login_baseapp(false);

		// 协议表此刻才完整（loginapp + baseapp 消息 + 实体定义都已解析完）。
		// 仅在调试开关打开时自动打印，正常游戏不会输出，避免刷控制台。
		if (KBEngine.__AUTO_DUMP_PROTOCOL)
		{
			setTimeout(function () {
				try
				{
					console.log("[协议表] 实体定义已加载，开始自动导出…");
					KBEngine.__printProtocol(KBEngine.__AUTO_DUMP_CHUNK || 1500);
				}
				catch (error)
				{
					console.error("[协议表] 自动导出失败: " + error);
				}
			}, 800);
		}
	}

	this.importClientMessages = function(stream)
	{
		var app = KBEngine.app;

		while(app.currMsgCount > 0)
		{
			app.currMsgCount--;
		
			var msgid = stream.readUint16();
			var msglen = stream.readInt16();
			var msgname = stream.readString();
			var argtype = stream.readInt8();
			var argsize = stream.readUint8();
			var argstypes = new Array(argsize);
			
			for(var i=0; i<argsize; i++)
			{
				argstypes[i] = stream.readUint8();
			}
			
			var handler = null;
			var isClientMethod = msgname.indexOf("Client_") >= 0;
			if(isClientMethod)
			{
				handler = app[msgname];
				if(handler == null || handler == undefined)
				{
					KBEngine.WARNING_MSG("KBEngineApp::onImportClientMessages[" + app.currserver + "]: interface(" + msgname + "/" + msgid + ") no implement!");
					handler = null;
				}
				else
				{
					KBEngine.INFO_MSG("KBEngineApp::onImportClientMessages: import(" + msgname + ") successfully!");
				}
			}
	
			if(msgname.length > 0)
			{
				KBEngine.messages[msgname] = new KBEngine.Message(msgid, msgname, msglen, argtype, argstypes, handler);
				
				if(isClientMethod)
					KBEngine.clientmessages[msgid] = KBEngine.messages[msgname];
				else
					KBEngine.messages[KBEngine.app.currserver][msgid] = KBEngine.messages[msgname];
			}
			else
			{
				KBEngine.messages[app.currserver][msgid] = new KBEngine.Message(msgid, msgname, msglen, argtype, argstypes, handler);
			}
		};

		app.onImportClientMessagesCompleted();
		app.currMsgID = 0;
		app.currMsgLen = 0;
		app.currMsgCount = 0;
		app.fragmentStream = null;
	}
	
	this.Client_onImportClientMessages = function(msg)
	{
		var stream = new KBEngine.MemoryStream(msg.data);
		stream.wpos = msg.data.byteLength;
		var app = KBEngine.app;

		if(app.currMsgID == 0)
		{
			app.currMsgID = stream.readUint16();
		} 

		if(app.currMsgID == KBEngine.messages.onImportClientMessages.id)
		{
			if(app.currMsgLen == 0) 
			{
				app.currMsgLen = stream.readUint16();
				app.currMsgCount = stream.readUint16();
			}
			
			var FragmentDataTypes = KBEngine.FragmentDataTypes
			if(stream.length() + 2 < app.currMsgLen && app.fragmentStream == null)
			{
				app.writeFragmentMessage(FragmentDataTypes.FRAGMENT_DATA_MESSAGE_BODY, stream, app.currMsgLen - 2);
			}
			else if(app.fragmentStream != null)
			{
				app.mergeFragmentMessage(stream);
				
				if(app.fragmentStream.length() + 2 >= app.currMsgLen)
				{
					app.importClientMessages(app.fragmentStream);
				}
			}
			else
			{
				app.importClientMessages(stream);
			}
		}
		else
		{
			KBEngine.ERROR_MSG("KBEngineApp::onmessage: not found msg(" + app.currMsgID + ")!");
		}
	}
	
	this.createAccount = function(username, password, datas)
	{  
		KBEngine.app.reset();
		KBEngine.app.username = username;
		KBEngine.app.password = password;
		KBEngine.app.clientdatas = datas;
		
		KBEngine.app.createAccount_loginapp(true);
	}
	
	this.getServerAddr = function(ip, port)
	{
		if(KBEngine.app.isWss && KBEngine.app.wssProxyBaseURL)
		{
			var portText = String(port);
			var portNumber = parseInt(portText, 10);
			if(!/^\d+$/.test(portText) || portNumber < 1 || portNumber > 65535)
			{
				KBEngine.ERROR_MSG("KBEngineApp::getServerAddr: invalid WSS proxy port(" + portText + ")!");
				return "";
			}

			if(KBEngine.app.wssProxyAllowedPorts.length > 0 &&
				KBEngine.app.wssProxyAllowedPorts.indexOf(portNumber) < 0)
			{
				KBEngine.ERROR_MSG("KBEngineApp::getServerAddr: WSS proxy port(" + portText + ") is not allowed!");
				return "";
			}

			var proxyBaseURL = KBEngine.app.wssProxyBaseURL;
			if(proxyBaseURL.charAt(proxyBaseURL.length - 1) != "/")
				proxyBaseURL += "/";

			return proxyBaseURL + portText + "/";
		}

		var serverAddr = KBEngine.app.protocol + ip;
		if(port != "")
		{
			serverAddr += ":" + port;
		}
		
		return serverAddr;
	}
	
	this.createAccount_loginapp = function(noconnect)
	{  
		if(noconnect)
		{
			var serverAddr = this.getServerAddr(KBEngine.app.ip, KBEngine.app.port);
			KBEngine.INFO_MSG("KBEngineApp::createAccount_loginapp: start connect to " + serverAddr + "!");
			KBEngine.app.currconnect = "loginapp";
			if(KBEngine.app.connect(serverAddr))
				KBEngine.app.socket.onopen = KBEngine.app.onOpenLoginapp_createAccount;
		}
		else
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Loginapp_reqCreateAccount);
			bundle.writeString(KBEngine.app.username);
			bundle.writeString(KBEngine.app.password);
			bundle.writeBlob(KBEngine.app.clientdatas);
			bundle.send(KBEngine.app);
		}
	}
	
	this.bindAccountEmail = function(emailAddress)
	{  
		var bundle = new KBEngine.Bundle();
		bundle.newMessage(KBEngine.messages.Baseapp_reqAccountBindEmail);
		bundle.writeInt32(KBEngine.app.entity_id);
		bundle.writeString(KBEngine.app.password);
		bundle.writeString(emailAddress);
		bundle.send(KBEngine.app);
	}
	
	this.newPassword = function(old_password, new_password)
	{
		var bundle = new KBEngine.Bundle();
		bundle.newMessage(KBEngine.messages.Baseapp_reqAccountNewPassword);
		bundle.writeInt32(KBEngine.app.entity_id);
		bundle.writeString(old_password);
		bundle.writeString(new_password);
		bundle.send(KBEngine.app);
	}
	
	this.login = function(username, password, datas)
	{  
		KBEngine.app.reset();
		KBEngine.app.username = username;
		KBEngine.app.password = password;
		KBEngine.app.clientdatas = datas;
		
		KBEngine.app.login_loginapp(true);
	}
	
	this.logout = function()
	{
		// 引擎重启或连接尚未完成时，消息定义可能不存在。
		// 登出属于尽力通知，不能因为构造不了登出包而阻断场景/引擎销毁。
		if(!KBEngine.app || !KBEngine.messages || !KBEngine.messages.Baseapp_logoutBaseapp)
		{
			KBEngine.WARNING_MSG("KBEngineApp::logout: logout message is unavailable, skip.");
			return;
		}

		var bundle = new KBEngine.Bundle();
		bundle.newMessage(KBEngine.messages.Baseapp_logoutBaseapp);
		bundle.writeUint64(KBEngine.app.entity_uuid);
		bundle.writeInt32(KBEngine.app.entity_id);
		bundle.send(KBEngine.app);
	}
	
	this.login_loginapp = function(noconnect)
	{  
		if(noconnect)
		{
			var serverAddr = this.getServerAddr(KBEngine.app.ip, KBEngine.app.port);
			KBEngine.INFO_MSG("KBEngineApp::login_loginapp: start connect to " + serverAddr + "!");
			KBEngine.app.currconnect = "loginapp";
			if(KBEngine.app.connect(serverAddr))
				KBEngine.app.socket.onopen = KBEngine.app.onOpenLoginapp_login;
		}
		else
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Loginapp_login);
			bundle.writeInt8(KBEngine.app.args.clientType); // clientType
			bundle.writeBlob(KBEngine.app.clientdatas);
			bundle.writeString(KBEngine.app.username);
			bundle.writeString(KBEngine.app.password);
			bundle.send(KBEngine.app);
		}
	}

	this.onOpenLoginapp_resetpassword = function()
	{  
		KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_resetpassword: successfully!");
		KBEngine.app.currserver = "loginapp";
		KBEngine.app.currstate = "resetpassword";
		
		KBEngine.__initStaticProtocol();
		
		if(!KBEngine.app.loginappMessageImported && !KBEngine.__staticReady)
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Loginapp_importClientMessages);
			bundle.send(KBEngine.app);
			KBEngine.app.socket.onmessage = KBEngine.app.Client_onImportClientMessages;  
			KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_resetpassword: start importClientMessages ...");
		}
		else
		{
			KBEngine.app.loginappMessageImported = true;
			KBEngine.app.socket.onmessage = KBEngine.app.onmessage;
			if(KBEngine.__staticReady)
				KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_resetpassword: 使用静态协议表，跳过 importClientMessages");
			else
				KBEngine.INFO_MSG("KBEngineApp::onOpenLoginapp_resetpassword: 协议消息已由服务器动态下发并导入过，跳过重复 importClientMessages（静态协议表未启用）");
			KBEngine.app.onImportClientMessagesCompleted();
		}
	}

	this.reset_password = function(username)
	{ 
		KBEngine.app.reset();
		KBEngine.app.username = username;
		KBEngine.app.resetpassword_loginapp(true);
	}
	
	this.resetpassword_loginapp = function(noconnect)
	{  
		if(noconnect)
		{
			var serverAddr = this.getServerAddr(KBEngine.app.ip, KBEngine.app.port);
			KBEngine.INFO_MSG("KBEngineApp::resetpassword_loginapp: start connect to " + serverAddr + "!");
			KBEngine.app.currconnect = "loginapp";
			if(KBEngine.app.connect(serverAddr))
				KBEngine.app.socket.onopen = KBEngine.app.onOpenLoginapp_resetpassword;
		}
		else
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Loginapp_reqAccountResetPassword);
			bundle.writeString(KBEngine.app.username);
			bundle.send(KBEngine.app);
		}
	}
	
	this.onOpenBaseapp = function()
	{
		KBEngine.INFO_MSG("KBEngineApp::onOpenBaseapp: successfully!");
		KBEngine.app.currserver = "baseapp";
		
		KBEngine.__initStaticProtocol();
		
		if(!KBEngine.app.baseappMessageImported && !KBEngine.__staticReady)
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Baseapp_importClientMessages);
			bundle.send(KBEngine.app);
			KBEngine.app.socket.onmessage = KBEngine.app.Client_onImportClientMessages;  
			KBEngine.Event.fire("Baseapp_importClientMessages");
		}
		else
		{
			KBEngine.app.baseappMessageImported = true;
			KBEngine.app.socket.onmessage = KBEngine.app.onmessage;
			if(KBEngine.__staticReady)
				KBEngine.INFO_MSG("KBEngineApp::onOpenBaseapp: 使用静态协议表，跳过 importClientMessages");
			else
				KBEngine.INFO_MSG("KBEngineApp::onOpenBaseapp: Baseapp 协议消息已由服务器动态下发并导入过，跳过重复 importClientMessages（静态协议表未启用）");
			KBEngine.app.onImportClientMessagesCompleted();
		}
	}
	
	this.login_baseapp = function(noconnect)
	{  
		if(noconnect)
		{
			KBEngine.Event.fire(KBEngine.EventTypes.onLoginBaseapp);
			var serverAddr = this.getServerAddr(KBEngine.app.defBaseAppIP, KBEngine.app.baseappPort);
			KBEngine.INFO_MSG("KBEngineApp::login_baseapp: start connect to " + serverAddr + "!");
			KBEngine.app.currconnect = "baseapp";
			KBEngine.app.connect(serverAddr);
			
			if(KBEngine.app.socket != undefined && KBEngine.app.socket != null)
				KBEngine.app.socket.onopen = KBEngine.app.onOpenBaseapp;  
		}
		else
		{
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Baseapp_loginBaseapp);
			bundle.writeString(KBEngine.app.username);
			bundle.writeString(KBEngine.app.password);
			bundle.send(KBEngine.app);
		}
	}
	
	this.reloginBaseapp = function()
	{
		var dateObject = new Date();
		KBEngine.app.lastTickTime = dateObject.getTime();
		KBEngine.app.lastTickCBTime = dateObject.getTime();

		if(KBEngine.app.socket != undefined && KBEngine.app.socket != null)
			return;
		
		KBEngine.app.resetSocket();
		KBEngine.Event.fire(KBEngine.EventTypes.onReloginBaseapp);

		var serverAddr = this.getServerAddr(KBEngine.app.defBaseAppIP, KBEngine.app.baseappPort);
		KBEngine.INFO_MSG("KBEngineApp::reloginBaseapp: start connect to " + serverAddr + "!");
		KBEngine.app.currconnect = "baseapp";
		KBEngine.app.connect(serverAddr);
		
		if(KBEngine.app.socket != undefined && KBEngine.app.socket != null)
			KBEngine.app.socket.onopen = KBEngine.app.onReOpenBaseapp;  
	}
	
	this.onReOpenBaseapp = function()
	{
		KBEngine.INFO_MSG("KBEngineApp::onReOpenBaseapp: successfully!");
		KBEngine.app.currserver = "baseapp";
		
		var bundle = new KBEngine.Bundle();
		bundle.newMessage(KBEngine.messages.Baseapp_reloginBaseapp);
		bundle.writeString(KBEngine.app.username);
		bundle.writeString(KBEngine.app.password);
		bundle.writeUint64(KBEngine.app.entity_uuid);
		bundle.writeInt32(KBEngine.app.entity_id);
		bundle.send(KBEngine.app);
		
		var dateObject = new Date();
		KBEngine.app.lastTickCBTime = dateObject.getTime();
	}
	
	this.Client_onHelloCB = function(args)
	{
		KBEngine.app.serverVersion = args.readString();
		KBEngine.app.serverScriptVersion = args.readString();
		KBEngine.app.serverProtocolMD5 = args.readString();
		KBEngine.app.serverEntityDefMD5 = args.readString();
		// 按 server 分别留存：loginapp 与 baseapp 的协议 MD5 不同，
		// 而 app.serverProtocolMD5 会被后连接的那一端覆盖，导出时需要两份。
		if (!KBEngine.app.protocolMD5ByServer) KBEngine.app.protocolMD5ByServer = {};
		KBEngine.app.protocolMD5ByServer[KBEngine.app.currserver] = KBEngine.app.serverProtocolMD5;
		KBEngine.app.entityDefMD5ByServer = KBEngine.app.entityDefMD5ByServer || {};
		KBEngine.app.entityDefMD5ByServer[KBEngine.app.currserver] = KBEngine.app.serverEntityDefMD5;
		
		// 静态协议表模式：摘要必须与服务端一致，否则提示升级并断开，
		// 避免带着错误协议进入游戏后反复重连。
		if(!KBEngine.__verifyStaticMD5(KBEngine.app.currserver))
		{
			KBEngine.app.disconnect();
			// 这里刻意不 fire onConnectionState(false)：
			// 该事件会触发 GameDataManager 的自动重连，导致协议不匹配时无限重试。
			// 改由 onProtocolMismatch 让 UI 提示升级，并要求玩家主动更新客户端。
			return;
		}
		
		var ctype = args.readInt32();
		
		KBEngine.INFO_MSG("KBEngineApp::Client_onHelloCB: verInfo(" + KBEngine.app.serverVersion + "), scriptVerInfo(" + 
			KBEngine.app.serverScriptVersion + "), serverProtocolMD5(" + KBEngine.app.serverProtocolMD5 + "), serverEntityDefMD5(" + 
			KBEngine.app.serverEntityDefMD5 + "), ctype(" + ctype + ")!");
		
		var dateObject = new Date();
		KBEngine.app.lastTickCBTime = dateObject.getTime();
	}
	
	this.Client_onLoginFailed = function(args)
	{
		var failedcode = args.readUint16();
		KBEngine.app.serverdatas = args.readBlob();
		// 自定义服务端错误码可能早于 server_errors.xml 下发到客户端。
		// 登录失败事件必须继续派发，否则业务层无法关闭 loading，也会不断自动重试。
		var serverError = KBEngine.app.serverErrs[failedcode];
		var errorName = serverError == undefined ? "UNKNOWN_SERVER_ERROR_" + failedcode : serverError.name;
		KBEngine.ERROR_MSG("KBEngineApp::Client_onLoginFailed: failedcode(" + errorName + "), datas(" + KBEngine.app.serverdatas.length + ")!");
		// 第二个参数把服务端附带的 serverdatas（Uint8Array）一并派发：封号等自定义失败码用它携带
		// UTF-8 文本（例如 0xA05 封号原因），不能只传 failedcode 让业务层丢掉这段数据。
		KBEngine.Event.fire(KBEngine.EventTypes.onLoginFailed, failedcode, KBEngine.app.serverdatas);
	}
	
	this.Client_onLoginSuccessfully = function(args)
	{
		var accountName = args.readString();
		KBEngine.app.username = accountName;
		KBEngine.app.baseappIp = args.readString();
		// 网关模式下把服务端返回的 KBE 原始端口映射到网关入口（如 20016 -> 30016）
		KBEngine.app.baseappPort = KBEngine.__mapGatewayPort(args.readUint16());
		KBEngine.app.serverdatas = args.readBlob();
		
		KBEngine.INFO_MSG("KBEngineApp::Client_onLoginSuccessfully: accountName(" + accountName + "), addr(" + 
				KBEngine.app.baseappIp + ":" + KBEngine.app.baseappPort + "), datas(" + KBEngine.app.serverdatas.length + ")!");
		
		KBEngine.app.disconnect();
		KBEngine.app.login_baseapp(true);
	}
	
	this.Client_onLoginBaseappFailed = function(failedcode)
	{
		KBEngine.ERROR_MSG("KBEngineApp::Client_onLoginBaseappFailed111: failedcode(" + KBEngine.app.serverErrs[failedcode].name + ")!");
		KBEngine.Event.fire("onLoginBaseappFailed", failedcode);
	}

	this.Client_onReloginBaseappFailed = function(failedcode)
	{
		KBEngine.ERROR_MSG("KBEngineApp::Client_onReloginBaseappFailed: failedcode(" + KBEngine.app.serverErrs[failedcode].name + ")!");
		KBEngine.Event.fire(KBEngine.EventTypes.onReloginBaseappFailed, failedcode);
	}

	this.Client_onReloginBaseappSuccessfully = function(stream)
	{
		KBEngine.app.entity_uuid = stream.readUint64();
		KBEngine.DEBUG_MSG("KBEngineApp::Client_onReloginBaseappSuccessfully: " + KBEngine.app.username);
		KBEngine.Event.fire(KBEngine.EventTypes.onReloginBaseappSuccessfully);
	}
	
	this.entityclass = {};
	this.getentityclass = function(entityType)
	{
		var runclass = KBEngine.app.entityclass[entityType];
		if(runclass == undefined)
		{
			runclass = KBEngine[entityType];
			if(runclass == undefined)
			{
				KBEngine.ERROR_MSG("KBEngineApp::getentityclass: entityType(" + entityType + ") is error!");
				return runclass;
			}
			else
				KBEngine.app.entityclass[entityType] = runclass;
		}

		return runclass;
	}
	
	this.Client_onCreatedProxies = function(rndUUID, eid, entityType)
	{
		KBEngine.INFO_MSG("KBEngineApp::Client_onCreatedProxies: eid(" + eid + "), entityType(" + entityType + ")!");
		
		var entity = KBEngine.app.entities[eid];
		
		KBEngine.app.entity_uuid = rndUUID;
		KBEngine.app.entity_id = eid;
		
		if(entity == undefined)
		{
			var runclass = KBEngine.app.getentityclass(entityType);
			if(runclass == undefined)
				return;
			
			var entity = new runclass();
			entity.id = eid;
			entity.className = entityType;
			
			entity.base = new KBEngine.EntityCall();
			entity.base.id = eid;
			entity.base.className = entityType;
			entity.base.type = KBEngine.ENTITYCALL_TYPE_BASE;
			
			KBEngine.app.entities[eid] = entity;
			
			var entityMessage = KBEngine.bufferedCreateEntityMessages[eid];
			if(entityMessage != undefined)
			{
				KBEngine.app.Client_onUpdatePropertys(entityMessage);
				delete KBEngine.bufferedCreateEntityMessages[eid];
			}
				
			entity.__init__();
			entity.inited = true;
			
			if(KBEngine.app.args.isOnInitCallPropertysSetMethods)
				entity.callPropertysSetMethods();
		}
		else
		{
			var entityMessage = KBEngine.bufferedCreateEntityMessages[eid];
			if(entityMessage != undefined)
			{
				KBEngine.app.Client_onUpdatePropertys(entityMessage);
				delete KBEngine.bufferedCreateEntityMessages[eid];
			}
		}
	}
	
	this.getViewEntityIDFromStream = function(stream)
	{
		var id = 0;
		if(KBEngine.app.entityIDAliasIDList.Length > 255)
		{
			id = stream.readInt32();
		}
		else
		{
			var aliasID = stream.readUint8();

			// 如果为0且客户端上一步是重登陆或者重连操作并且服务端entity在断线期间一直处于在线状态
			// 则可以忽略这个错误, 因为cellapp可能一直在向baseapp发送同步消息， 当客户端重连上时未等
			// 服务端初始化步骤开始则收到同步信息, 此时这里就会出错。
			if(KBEngine.app.entityIDAliasIDList.length <= aliasID)
				return 0;
		
			id = KBEngine.app.entityIDAliasIDList[aliasID];
		}
		
		return id;
	}
	
	this.onUpdatePropertys_ = function(eid, stream)
	{
		var entity = KBEngine.app.entities[eid];
		
		if(entity == undefined)
		{
			var entityMessage = KBEngine.bufferedCreateEntityMessages[eid];
			if(entityMessage != undefined)
			{
				KBEngine.ERROR_MSG("KBEngineApp::Client_onUpdatePropertys: entity(" + eid + ") not found!");
				return;
			}
			
			var stream1 = new KBEngine.MemoryStream(stream.buffer);
			stream1.wpos = stream.wpos;
			stream1.rpos = stream.rpos - 4;
			KBEngine.bufferedCreateEntityMessages[eid] = stream1;
			return;
		}
		
		var currModule = KBEngine.moduledefs[entity.className];
		var pdatas = currModule.propertys;
		while(stream.length() > 0)
		{
			var utype = 0;
			if(currModule.usePropertyDescrAlias)
				utype = stream.readUint8();
			else
				utype = stream.readUint16();
		
			var propertydata = pdatas[utype];
			var setmethod = propertydata[5];
			var flags = propertydata[6];
			var val = propertydata[4].createFromStream(stream);
			var oldval = entity[propertydata[2]];
			
			//KBEngine.INFO_MSG("KBEngineApp::Client_onUpdatePropertys: " + entity.className + "(id=" + eid  + " " + propertydata[2] + ", val=" + val + ")!");
			
			entity[propertydata[2]] = val;
			if(setmethod != null)
			{
				// base类属性或者进入世界后cell类属性会触发set_*方法
				if(flags == 0x00000020 || flags == 0x00000040)
				{
					if(entity.inited)
						setmethod.call(entity, oldval);
				}
				else
				{
					if(entity.inWorld)
						setmethod.call(entity, oldval);
				}
			}
		}
	}

	this.Client_onUpdatePropertysOptimized = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		KBEngine.app.onUpdatePropertys_(eid, stream);
	}
	
	this.Client_onUpdatePropertys = function(stream)
	{
		var eid = stream.readInt32();
		KBEngine.app.onUpdatePropertys_(eid, stream);
	}

	this.onRemoteMethodCall_ = function(eid, stream)
	{
		var entity = KBEngine.app.entities[eid];
		
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onRemoteMethodCall: entity(" + eid + ") not found!");
			return;
		}
		
		var methodUtype = 0;
		if(KBEngine.moduledefs[entity.className].useMethodDescrAlias)
			methodUtype = stream.readUint8();
		else
			methodUtype = stream.readUint16();
		
		var methoddata = KBEngine.moduledefs[entity.className].methods[methodUtype];
		var args = [];
		var argsdata = methoddata[3];
		for(var i=0; i<argsdata.length; i++)
		{
			args.push(argsdata[i].createFromStream(stream));
		}
		
		if(entity[methoddata[2]] != undefined)
		{
			entity[methoddata[2]].apply(entity, args);
		}
		else
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onRemoteMethodCall: entity(" + eid + ") not found method(" + methoddata[2] + ")!");
		}
	}
	
	this.Client_onRemoteMethodCallOptimized = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		KBEngine.app.onRemoteMethodCall_(eid, stream);
	}
	
	this.Client_onRemoteMethodCall = function(stream)
	{
		var eid = stream.readInt32();
		KBEngine.app.onRemoteMethodCall_(eid, stream);
	}
	
	this.Client_onEntityEnterWorld = function(stream)
	{
		var eid = stream.readInt32();
		if(KBEngine.app.entity_id > 0 && eid != KBEngine.app.entity_id)
			KBEngine.app.entityIDAliasIDList.push(eid)
		
		var entityType;
		if(KBEngine.moduledefs.Length > 255)
			entityType = stream.readUint16();
		else
			entityType = stream.readUint8();
		
		var isOnGround = true;
		
		if(stream.length() > 0)
			isOnGround = stream.readInt8();
		
		entityType = KBEngine.moduledefs[entityType].name;
		KBEngine.INFO_MSG("KBEngineApp::Client_onEntityEnterWorld: " + entityType + "(" + eid + "), spaceID(" + KBEngine.app.spaceID + "), isOnGround(" + isOnGround + ")!");
		
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			var entityMessage = KBEngine.bufferedCreateEntityMessages[eid];
			if(entityMessage == undefined)
			{
				KBEngine.ERROR_MSG("KBEngineApp::Client_onEntityEnterWorld: entity(" + eid + ") not found!");
				return;
			}
			
			var runclass = KBEngine.app.getentityclass(entityType);
			if(runclass == undefined)
				return;
			
			var entity = new runclass();
			entity.id = eid;
			entity.className = entityType;
			
			entity.cell = new KBEngine.EntityCall();
			entity.cell.id = eid;
			entity.cell.className = entityType;
			entity.cell.type = KBEngine.ENTITYCALL_TYPE_CELL;
			
			KBEngine.app.entities[eid] = entity;
			
			KBEngine.app.Client_onUpdatePropertys(entityMessage);
			delete KBEngine.bufferedCreateEntityMessages[eid];
			
			entity.isOnGround = isOnGround > 0;
			entity.__init__();
			entity.inited = true;
			entity.inWorld = true;
			entity.enterWorld();
			
			if(KBEngine.app.args.isOnInitCallPropertysSetMethods)
				entity.callPropertysSetMethods();
			
			entity.set_direction(entity.direction);
			entity.set_position(entity.position);
		}
		else
		{
			if(!entity.inWorld)
			{
				entity.cell = new KBEngine.EntityCall();
				entity.cell.id = eid;
				entity.cell.className = entityType;
				entity.cell.type = KBEngine.ENTITYCALL_TYPE_CELL;

				// 安全起见， 这里清空一下
				// 如果服务端上使用giveClientTo切换控制权
				// 之前的实体已经进入世界， 切换后的实体也进入世界， 这里可能会残留之前那个实体进入世界的信息
				KBEngine.app.entityIDAliasIDList = [];
				KBEngine.app.entities = {}
				KBEngine.app.entities[entity.id] = entity;

				entity.set_direction(entity.direction);
				entity.set_position(entity.position);

				KBEngine.app.entityServerPos.x = entity.position.x;
				KBEngine.app.entityServerPos.y = entity.position.y;
				KBEngine.app.entityServerPos.z = entity.position.z;
				
				entity.isOnGround = isOnGround > 0;
				entity.inWorld = true;
				entity.enterWorld();
				
				if(KBEngine.app.args.isOnInitCallPropertysSetMethods)
					entity.callPropertysSetMethods();
			}
		}
	}

	this.Client_onEntityLeaveWorldOptimized = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		KBEngine.app.Client_onEntityLeaveWorld(eid);
	}
	
	this.Client_onEntityLeaveWorld = function(eid)
	{
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onEntityLeaveWorld: entity(" + eid + ") not found!");
			return;
		}
		
		if(entity.inWorld)
			entity.leaveWorld();
		
		if(KBEngine.app.entity_id > 0 && eid != KBEngine.app.entity_id)
		{
			var newArray0 = [];

			for(var i=0; i<KBEngine.app.controlledEntities.length; i++)
			{
				if(KBEngine.app.controlledEntities[i] != eid)
				{
			       	newArray0.push(KBEngine.app.controlledEntities[i]);
				}
				else
				{
					KBEngine.Event.fire(KBEngine.EventTypes.onLoseControlledEntity);
				}
			}
			
			KBEngine.app.controlledEntities = newArray0
				
			delete KBEngine.app.entities[eid];
			
			var newArray = [];
			for(var i=0; i<KBEngine.app.entityIDAliasIDList.length; i++)
			{
				if(KBEngine.app.entityIDAliasIDList[i] != eid)
				{
					newArray.push(KBEngine.app.entityIDAliasIDList[i]);
				}
			}
			
			KBEngine.app.entityIDAliasIDList = newArray
		}
		else
		{
			KBEngine.app.clearSpace(false);
			entity.cell = null;
		}
	}

	this.Client_onEntityDestroyed = function(eid)
	{
		KBEngine.INFO_MSG("KBEngineApp::Client_onEntityDestroyed: entity(" + eid + ")!");
		
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onEntityDestroyed: entity(" + eid + ") not found!");
			return;
		}

		if(entity.inWorld)
		{
			if(KBEngine.app.entity_id == eid)
				KBEngine.app.clearSpace(false);

			entity.leaveWorld();
		}
			
		delete KBEngine.app.entities[eid];
	}
	
	this.Client_onEntityEnterSpace = function(stream)
	{
		var eid = stream.readInt32();
		KBEngine.app.spaceID = stream.readUint32();
		var isOnGround = true;
		
		if(stream.length() > 0)
			isOnGround = stream.readInt8();
		
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onEntityEnterSpace: entity(" + eid + ") not found!");
			return;
		}
		
		entity.isOnGround = isOnGround;
		KBEngine.app.entityServerPos.x = entity.position.x;
		KBEngine.app.entityServerPos.y = entity.position.y;
		KBEngine.app.entityServerPos.z = entity.position.z;
		entity.enterSpace();
	}
	
	this.Client_onEntityLeaveSpace = function(eid)
	{
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onEntityLeaveSpace: entity(" + eid + ") not found!");
			return;
		}
		
		KBEngine.app.clearSpace(false);
		entity.leaveSpace();
	}

	this.Client_onKicked = function(failedcode)
	{
		// 服务端错误描述可能尚未导入，仍必须派发onKicked让业务层停止自动重连。
		var serverError = KBEngine.app.serverErrs[failedcode];
		var errorName = serverError == undefined ? "UNKNOWN_SERVER_ERROR_" + failedcode : serverError.name;
		KBEngine.ERROR_MSG("KBEngineApp::Client_onKicked: failedcode(" + errorName + ")!");
		KBEngine.Event.fire("onKicked", failedcode);
	}

	this.Client_onCreateAccountResult = function(stream)
	{
		var retcode = stream.readUint16();
		var datas = stream.readBlob();
		
		KBEngine.Event.fire(KBEngine.EventTypes.onCreateAccountResult, retcode, datas);
		
		if(retcode != 0)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onCreateAccountResult: " + KBEngine.app.username + " create is failed! code=" + KBEngine.app.serverErrs[retcode].name + "!");
			return;
		}

		KBEngine.INFO_MSG("KBEngineApp::Client_onCreateAccountResult: " + KBEngine.app.username + " create is successfully!");
	}

	this.Client_onControlEntity = function(eid, isControlled)
	{
		var eid = stream.readInt32();
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onControlEntity: entity(" + eid + ") not found!");
			return;
		}
		
		var isCont = isControlled != 0;
		if (isCont)
		{
			// 如果被控制者是玩家自己，那表示玩家自己被其它人控制了
			// 所以玩家自己不应该进入这个被控制列表
			if (KBEngine.app.player().id != entity.id)
			{
				KBEngine.app.controlledEntities.push(entity)
			}
		}
		else
		{
			var newArray = [];

			for(var i=0; i<KBEngine.app.controlledEntities.length; i++)
				if(KBEngine.app.controlledEntities[i] != entity.id)
			       	newArray.push(KBEngine.app.controlledEntities[i]);
			
			KBEngine.app.controlledEntities = newArray
		}
		
		entity.isControlled = isCont;
		
		try
		{
			entity.onControlled(isCont);
			KBEngine.Event.fire(KBEngine.EventTypes.onControlled, entity, isCont);
		}
		catch (e)
		{
			KBEngine.ERROR_MSG("KBEngine::Client_onControlEntity: entity id = '" + eid + "', is controlled = '" + isCont + "', error = '" + e + "'");
		}
	}

	this.updatePlayerToServer = function()
	{
		var player = KBEngine.app.player();
		if(player == undefined || player.inWorld == false || KBEngine.app.spaceID == 0 || player.isControlled)
			return;
		
		if(player.entityLastLocalPos.distance(player.position) > 0.001 || player.entityLastLocalDir.distance(player.direction) > 0.001)
		{
			// 记录玩家最后一次上报位置时自身当前的位置
			player.entityLastLocalPos.x = player.position.x;
			player.entityLastLocalPos.y = player.position.y;
			player.entityLastLocalPos.z = player.position.z;
			player.entityLastLocalDir.x = player.direction.x;
			player.entityLastLocalDir.y = player.direction.y;
			player.entityLastLocalDir.z = player.direction.z;	
							
			var bundle = new KBEngine.Bundle();
			bundle.newMessage(KBEngine.messages.Baseapp_onUpdateDataFromClient);
			bundle.writeFloat(player.position.x);
			bundle.writeFloat(player.position.y);
			bundle.writeFloat(player.position.z);
			bundle.writeFloat(player.direction.x);
			bundle.writeFloat(player.direction.y);
			bundle.writeFloat(player.direction.z);
			bundle.writeUint8(player.isOnGround);
			bundle.writeUint32(KBEngine.app.spaceID);
			bundle.send(KBEngine.app);
		}
		
		// 开始同步所有被控制了的entity的位置
		for (var eid in KBEngine.app.controlledEntities)  
		{ 
			var entity = KBEngine.app.controlledEntities[i];
			position = entity.position;
			direction = entity.direction;

			posHasChanged = entity.entityLastLocalPos.distance(position) > 0.001;
			dirHasChanged = entity.entityLastLocalDir.distance(direction) > 0.001;

			if (posHasChanged || dirHasChanged)
			{
				entity.entityLastLocalPos = position;
				entity.entityLastLocalDir = direction;

				var bundle = new KBEngine.Bundle();
				bundle.newMessage(KBEngine.messages.Baseapp_onUpdateDataFromClientForControlledEntity);
				bundle.writeInt32(entity.id);
				bundle.writeFloat(position.x);
				bundle.writeFloat(position.y);
				bundle.writeFloat(position.z);

				bundle.writeFloat(direction.x);
				bundle.writeFloat(direction.y);
				bundle.writeFloat(direction.z);
				bundle.writeUint8(entity.isOnGround);
				bundle.writeUint32(KBEngine.app.spaceID);
				bundle.send(KBEngine.app);
			}
		}
	}
	
	this.addSpaceGeometryMapping = function(spaceID, respath)
	{
		KBEngine.INFO_MSG("KBEngineApp::addSpaceGeometryMapping: spaceID(" + spaceID + "), respath(" + respath + ")!");
		
		KBEngine.app.spaceID = spaceID;
		KBEngine.app.spaceResPath = respath;
		KBEngine.Event.fire(KBEngine.EventTypes.addSpaceGeometryMapping, respath);
	}

	this.clearSpace = function(isAll)
	{
		KBEngine.app.entityIDAliasIDList = [];
		KBEngine.app.spacedata = {};
		KBEngine.app.clearEntities(isAll);
		KBEngine.app.isLoadedGeometry = false;
		KBEngine.app.spaceID = 0;
	}

	this.clearEntities = function(isAll)
	{
		KBEngine.app.controlledEntities = []

		if(!isAll)
		{
			var entity = KBEngine.app.player();
			
			for (var eid in KBEngine.app.entities)  
			{ 
				if(eid == entity.id)
					continue;
				
				if(KBEngine.app.entities[eid].inWorld)
				{
			    	KBEngine.app.entities[eid].leaveWorld();
			    }
			    
			    KBEngine.app.entities[eid].onDestroy();
			}  
				
			KBEngine.app.entities = {}
			KBEngine.app.entities[entity.id] = entity;
		}
		else
		{
			for (var eid in KBEngine.app.entities)  
			{ 
				if(KBEngine.app.entities[eid].inWorld)
			    {
			    	KBEngine.app.entities[eid].leaveWorld();
			    }
			    
			    KBEngine.app.entities[eid].onDestroy();
			}  
				
			KBEngine.app.entities = {}
		}
	}

	this.Client_initSpaceData = function(stream)
	{
		KBEngine.app.clearSpace(false);
		
		KBEngine.app.spaceID = stream.readInt32();
		while(stream.length() > 0)
		{
			var key = stream.readString();
			var value = stream.readString();
			KBEngine.app.Client_setSpaceData(KBEngine.app.spaceID, key, value);
		}
		
		KBEngine.INFO_MSG("KBEngineApp::Client_initSpaceData: spaceID(" + KBEngine.app.spaceID + "), datas(" + KBEngine.app.spacedata + ")!");
	}
	
	this.Client_setSpaceData = function(spaceID, key, value)
	{
		KBEngine.INFO_MSG("KBEngineApp::Client_setSpaceData: spaceID(" + spaceID + "), key(" + key + "), value(" + value + ")!");
		
		KBEngine.app.spacedata[key] = value;
		
		if(key == "_mapping")
			KBEngine.app.addSpaceGeometryMapping(spaceID, value);
		
		KBEngine.Event.fire(KBEngine.EventTypes.onSetSpaceData, spaceID, key, value);
	}
	
	this.Client_delSpaceData = function(spaceID, key)
	{
		KBEngine.INFO_MSG("KBEngineApp::Client_delSpaceData: spaceID(" + spaceID + "), key(" + key + ")!");
		
		delete KBEngine.app.spacedata[key];
		KBEngine.Event.fire(KBEngine.EventTypes.onDelSpaceData, spaceID, key);
	}
	
	this.Client_getSpaceData = function(spaceID, key)
	{
		return KBEngine.app.spacedata[key];
	}
	
	this.Client_onUpdateBasePos = function(x, y, z)
	{
		KBEngine.app.entityServerPos.x = x;
		KBEngine.app.entityServerPos.y = y;
		KBEngine.app.entityServerPos.z = z;
	}
	
	this.Client_onUpdateBasePosXZ = function(x, z)
	{
		KBEngine.app.entityServerPos.x = x;
		KBEngine.app.entityServerPos.z = z;
	}
	
	this.Client_onUpdateData = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onUpdateData: entity(" + eid + ") not found!");
			return;
		}
	}

	this.Client_onSetEntityPosAndDir = function(stream)
	{
		var eid = stream.readInt32();
		var entity = KBEngine.app.entities[eid];
		if(entity == undefined)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onSetEntityPosAndDir: entity(" + eid + ") not found!");
			return;
		}
		
		entity.position.x = stream.readFloat();
		entity.position.y = stream.readFloat();
		entity.position.z = stream.readFloat();
		entity.direction.x = stream.readFloat();
		entity.direction.y = stream.readFloat();
		entity.direction.z = stream.readFloat();
		
		// 记录玩家最后一次上报位置时自身当前的位置
		entity.entityLastLocalPos.x = entity.position.x;
		entity.entityLastLocalPos.y = entity.position.y;
		entity.entityLastLocalPos.z = entity.position.z;
		entity.entityLastLocalDir.x = entity.direction.x;
		entity.entityLastLocalDir.y = entity.direction.y;
		entity.entityLastLocalDir.z = entity.direction.z;	
				
		entity.set_direction(entity.direction);
		entity.set_position(entity.position);
	}
	
	this.Client_onUpdateData_ypr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var y = stream.readInt8();
		var p = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, y, p, r, -1);
	}
	
	this.Client_onUpdateData_yp = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var y = stream.readInt8();
		var p = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, y, p, KBEngine.KBE_FLT_MAX, -1);
	}
	
	this.Client_onUpdateData_yr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var y = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, y, KBEngine.KBE_FLT_MAX, r, -1);
	}
	
	this.Client_onUpdateData_pr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var p = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, p, r, -1);
	}
	
	this.Client_onUpdateData_y = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var y = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, y, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, -1);
	}
	
	this.Client_onUpdateData_p = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var p = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, p, KBEngine.KBE_FLT_MAX, -1);
	}
	
	this.Client_onUpdateData_r = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, r, -1);
	}
	
	this.Client_onUpdateData_xz = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, 1);
	}
	
	this.Client_onUpdateData_xz_ypr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();

		var y = stream.readInt8();
		var p = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], y, p, r, 1);
	}
	
	this.Client_onUpdateData_xz_yp = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();

		var y = stream.readInt8();
		var p = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], y, p, KBEngine.KBE_FLT_MAX, 1);
	}
	
	this.Client_onUpdateData_xz_yr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();

		var y = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], y, KBEngine.KBE_FLT_MAX, r, 1);
	}
	
	this.Client_onUpdateData_xz_pr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();

		var p = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], KBEngine.KBE_FLT_MAX, p, r, 1);
	}
	
	this.Client_onUpdateData_xz_y = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();

		var y = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], y, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, 1);
	}
	
	this.Client_onUpdateData_xz_p = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();

		var p = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], KBEngine.KBE_FLT_MAX, p, KBEngine.KBE_FLT_MAX, 1);
	}
	
	this.Client_onUpdateData_xz_r = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();

		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], KBEngine.KBE_FLT_MAX, xz[1], KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, r, 1);
	}
	
	this.Client_onUpdateData_xyz = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		KBEngine.app._updateVolatileData(eid, xz[0], y, xz[1], KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, 0);
	}
	
	this.Client_onUpdateData_xyz_ypr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		var yaw = stream.readInt8();
		var p = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], y, xz[1], yaw, p, r, 0);
	}
	
	this.Client_onUpdateData_xyz_yp = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		var yaw = stream.readInt8();
		var p = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], y, xz[1], yaw, p, KBEngine.KBE_FLT_MAX, 0);
	}
	
	this.Client_onUpdateData_xyz_yr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		var yaw = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], y, xz[1], yaw, KBEngine.KBE_FLT_MAX, r, 0);
	}
	
	this.Client_onUpdateData_xyz_pr = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		var p = stream.readInt8();
		var r = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, x, y, z, KBEngine.KBE_FLT_MAX, p, r, 0);
	}
	
	this.Client_onUpdateData_xyz_y = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		var yaw = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], y, xz[1], yaw, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, 0);
	}
	
	this.Client_onUpdateData_xyz_p = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		var p = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], y, xz[1], KBEngine.KBE_FLT_MAX, p, KBEngine.KBE_FLT_MAX, 0);
	}
	
	this.Client_onUpdateData_xyz_r = function(stream)
	{
		var eid = KBEngine.app.getViewEntityIDFromStream(stream);
		
		var xz = stream.readPackXZ();
		var y = stream.readPackY();
		
		var p = stream.readInt8();
		
		KBEngine.app._updateVolatileData(eid, xz[0], y, xz[1], r, KBEngine.KBE_FLT_MAX, KBEngine.KBE_FLT_MAX, 0);
	}
	
	this._updateVolatileData = function(entityID, x, y, z, yaw, pitch, roll, isOnGround)
	{
		var entity = KBEngine.app.entities[entityID];
		if(entity == undefined)
		{
			// 如果为0且客户端上一步是重登陆或者重连操作并且服务端entity在断线期间一直处于在线状态
			// 则可以忽略这个错误, 因为cellapp可能一直在向baseapp发送同步消息， 当客户端重连上时未等
			// 服务端初始化步骤开始则收到同步信息, 此时这里就会出错。			
			KBEngine.ERROR_MSG("KBEngineApp::_updateVolatileData: entity(" + entityID + ") not found!");
			return;
		}
		
		// 小于0不设置
		if(isOnGround >= 0)
		{
			entity.isOnGround = (isOnGround > 0);
		}
		
		var changeDirection = false;
		
		if(roll != KBEngine.KBE_FLT_MAX)
		{
			changeDirection = true;
			entity.direction.x = KBEngine.int82angle(roll, false);
		}

		if(pitch != KBEngine.KBE_FLT_MAX)
		{
			changeDirection = true;
			entity.direction.y = KBEngine.int82angle(pitch, false);
		}
		
		if(yaw != KBEngine.KBE_FLT_MAX)
		{
			changeDirection = true;
			entity.direction.z = KBEngine.int82angle(yaw, false);
		}
		
		var done = false;
		if(changeDirection == true)
		{
			KBEngine.Event.fire(KBEngine.EventTypes.set_direction, entity);		
			done = true;
		}
		
		var positionChanged = false;
		if(x != KBEngine.KBE_FLT_MAX || y != KBEngine.KBE_FLT_MAX || z != KBEngine.KBE_FLT_MAX)
			positionChanged = true;

		if (x == KBEngine.KBE_FLT_MAX) x = 0.0;
		if (y == KBEngine.KBE_FLT_MAX) y = 0.0;
		if (z == KBEngine.KBE_FLT_MAX) z = 0.0;
        
		if(positionChanged)
		{
			entity.position.x = x + KBEngine.app.entityServerPos.x;
			entity.position.y = y + KBEngine.app.entityServerPos.y;
			entity.position.z = z + KBEngine.app.entityServerPos.z;
			
			done = true;
			KBEngine.Event.fire(KBEngine.EventTypes.updatePosition, entity);
		}
		
		if(done)
			entity.onUpdateVolatileData();		
	}
	
	this.Client_onStreamDataStarted = function(id, datasize, descr)
	{
		KBEngine.Event.fire(KBEngine.EventTypes.onStreamDataStarted, id, datasize, descr);
	}
	
	this.Client_onStreamDataRecv = function(stream)
	{
		var id = stream.readUint16();
		var data = stream.readBlob();
		KBEngine.Event.fire(KBEngine.EventTypes.onStreamDataRecv, id, data);
	}
	
	this.Client_onStreamDataCompleted = function(id)
	{
		KBEngine.Event.fire(KBEngine.EventTypes.onStreamDataCompleted, id);
	}
	
	this.Client_onReqAccountResetPasswordCB = function(failedcode)
	{
		if(failedcode != 0)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onReqAccountResetPasswordCB: " + KBEngine.app.username + " is failed! code=" + KBEngine.app.serverErrs[failedcode].name + "!");
			return;
		}

		KBEngine.INFO_MSG("KBEngineApp::Client_onReqAccountResetPasswordCB: " + KBEngine.app.username + " is successfully!");
	}
	
	this.Client_onReqAccountBindEmailCB = function(failedcode)
	{
		if(failedcode != 0)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onReqAccountBindEmailCB: " + KBEngine.app.username + " is failed! code=" + KBEngine.app.serverErrs[failedcode].name + "!");
			return;
		}

		KBEngine.INFO_MSG("KBEngineApp::Client_onReqAccountBindEmailCB: " + KBEngine.app.username + " is successfully!");
	}
	
	this.Client_onReqAccountNewPasswordCB = function(failedcode)
	{
		if(failedcode != 0)
		{
			KBEngine.ERROR_MSG("KBEngineApp::Client_onReqAccountNewPasswordCB: " + KBEngine.app.username + " is failed! code=" + KBEngine.app.serverErrs[failedcode].name + "!");
			return;
		}

		KBEngine.INFO_MSG("KBEngineApp::Client_onReqAccountNewPasswordCB: " + KBEngine.app.username + " is successfully!");
	}
}

KBEngine.create = function(kbengineArgs)
{
	// if(KBEngine.app != undefined)
	// 	return;

	// 一些平台如小程序上可能没有assert
	if(console.assert == undefined)
	{
		console.assert = function(bRet, s)
		{
			if(!(bRet)) {
				KBEngine.ERROR_MSG(s);
			}
		}
	}

	if(kbengineArgs.constructor != KBEngine.KBEngineArgs)
	{
		KBEngine.ERROR_MSG("KBEngine.create(): args(" + kbengineArgs + ") error! not is KBEngine.KBEngineArgs");
		return;
	}
	
	new KBEngine.KBEngineApp(kbengineArgs);
	
	KBEngine.app.reset();
	KBEngine.app.installEvents();
	KBEngine.idInterval = setInterval(KBEngine.app.update, kbengineArgs.updateHZ);
}

KBEngine.destroy = function()
{
	if(KBEngine.idInterval != undefined)
		clearInterval(KBEngine.idInterval);
	
	if(KBEngine.app == undefined)
		return;
		
	KBEngine.app.uninstallEvents();
	KBEngine.app.reset();
	KBEngine.app = undefined;
}

try
{
	if(module != undefined)
	{
		module.exports = KBEngine;
	}
}
catch(e)
{
	
}

// 调试用：Cocos 会把本文件当作模块加载，顶层 var 不会进全局作用域。
// 挂一份到 window，方便在浏览器控制台直接调协议表导出函数。
// 仅影响调试便利性，不参与任何业务逻辑。
try
{
	if (typeof window !== "undefined" && window != null)
	{
		window.KBEngine = KBEngine;
	}
}
catch(e)
{
	
}

// ============================================================================
// 协议表导出（仅用于与服务端核对，不参与业务逻辑）
//
// 背景：KBEngine 连接时把完整协议定义下发到内存，抓包即可获得。
// 本导出生成一份与线上完全一致的协议表，交给服务端核对，
// 用于把「服务端下发协议定义」改为「客户端内置」。
//
// 用法（Web / 原生通用）：
//   KBEngine.__downloadProtocol()   Web 版触发文件下载
//   KBEngine.__dumpProtocol()       返回 JSON 字符串（手动复制用）
//
// 校验：输出含 serverProtocolMD5 / serverEntityDefMD5，
// 与服务端日志 Client_onHelloCB 里的值比对即可确认完整性。
// ============================================================================
KBEngine.__dumpProtocol = function ()
{
    // 类型的真实名称藏在 KBEngine.datatypes 的键里：
    // 同一个读取器对象会同时以 aliasID（数字）和类型名（如 STRING）为键注册两次，
    // 所以做一次反向映射，优先取非数字键，才能还原 "STRING"/"FIXED_DICT" 这些名字。
    var typeMap = (function () {
        var map = new Map();
        for (var tk in KBEngine.datatypes)
        {
            var tv = KBEngine.datatypes[tk];
            if (tv == null) continue;
            var prev = map.get(tv);
            // 已有数字键时用名字替换，已有的名字保持不动
            if (prev === undefined || /^\d+$/.test(prev)) map.set(tv, tk);
        }
        return map;
    })();

    // 基础类型白名单：这些名字与 utype 一一对应，不受别名污染。
    // KBEngine 把 BOOL 注册成 UINT8 的别名、UID 注册成 UINT16 的别名，
    // 二者共享同一对象，所以反查时优先用对象表(typeMap)，数字 utype 只做兜底。
    var BASE_TYPES = ["UINT8","UINT16","UINT32","UINT64","INT8","INT16","INT32","INT64",
                      "FLOAT","DOUBLE","STRING","VECTOR2","VECTOR3","VECTOR4",
                      "BLOB","UNICODE","PYTHON","ENTITYCALL","MAILBOX","DIRECTION3D"];

    // idMap 只收录基础白名单 + 自定义类型(FIXED_DICT / ARRAY)，避免别名覆盖。
    var idMap = (function () {
        var map = new Map();
        var src = KBEngine.datatype2id || {};
        for (var n in src) {
            if (BASE_TYPES.indexOf(n) >= 0) { map.set(src[n], n); }
        }
        // 自定义类型（HALL_INFOS / ROOM_INFOS 等）单独补进来，只取非基础名
        for (var n2 in src) {
            if (BASE_TYPES.indexOf(n2) >= 0) continue;
            var u = src[n2];
            if (!map.has(u)) { map.set(u, n2); }
        }
        return map;
    })();


    // KBEngine 的 readString 是逐字节 String.fromCharCode，非 ASCII 会变成 latin1 乱码。
    // 这里按 UTF-8 重新解码：先取每字符低 8 位还原字节，再用 TextDecoder 解码。
    function fixEncoding(text)
    {
        if (text == null || text === "") return text;
        var needs = false;
        for (var ci = 0; ci < text.length; ci++)
        {
            if (text.charCodeAt(ci) > 127) { needs = true; break; }
        }
        if (!needs) return text;
        try
        {
            var bytes = new Uint8Array(text.length);
            for (var bi = 0; bi < text.length; bi++)
            {
                bytes[bi] = text.charCodeAt(bi) & 0xFF;
            }
            if (typeof TextDecoder !== "undefined")
            {
                return new TextDecoder("utf-8").decode(bytes);
            }
        }
        catch (e)
        {
        }
        return text;
    }

    function typeName(t)
    {
        if (t == null) return "UNKNOWN";
        if (typeof t === "string") return t;
        // 对象反查优先：属性与实体方法的类型都是对象，这条例径最可靠，
        // 且 typeMap 建表时优先保留名字键，不会被 BOOL/UID 这类别名顶掉。
        if (typeMap.has(t)) return String(typeMap.get(t));
        // 数字 utype 兜底：只对基础白名单与自定义类型有效
        if (typeof t === "number")
        {
            var byId = idMap.get(t);
            if (byId !== undefined) return String(byId);
        }
        if (t.name && t.name !== "") return String(t.name);
        return "UNKNOWN";
    }

    // Message 构造时把 utype 换成了读取函数（bindReader），原始类型信息丢失。
    // 这里反查 bindReader 用了哪个 reader 方法，再用 idMap 还原类型名。
    var readerName = (function () {
        var map = new Map();
        var candidates = ["UINT8","UINT16","UINT32","UINT64","INT8","INT16","INT32","INT64",
                          "FLOAT","DOUBLE","STRING","VECTOR2","VECTOR3","VECTOR4","BLOB","UNICODE","PYTHON"];
        for (var ci = 0; ci < candidates.length; ci++)
        {
            var nm = candidates[ci];
            var id = KBEngine.datatype2id ? KBEngine.datatype2id[nm] : undefined;
            if (id === undefined) continue;
            var fn = null;
            try { fn = KBEngine.bindReader(id); } catch (e) { continue; }
            if (typeof fn === "function" && !map.has(fn)) map.set(fn, nm);
        }
        return map;
    })();

    function argTypeName(fn)
    {
        if (fn == null) return "UNKNOWN";
        if (typeof fn === "string") return fn;
        // 先按对象身份查 typeMap：基础类型对象在 datatypes 里以名字键注册，
        // 这里能拿到 UINT8 / FLOAT / STRING 这些基础名，不受别名污染。
        if (typeMap.has(fn)) return String(typeMap.get(fn));
        // 再查 bindReader 生成的基础 reader 单例
        if (readerName.has(fn)) return readerName.get(fn);
        if (typeof fn === "function")
        {
            // FIXED_DICT / ARRAY 绑定出的是闭包，名字无法还原，
            // 统一标记为 COMPLEX；这些消息都是 length: 2 的错误码，
            // 实际类型为 UINT16，交付文档里会单独标注。
            return "COMPLEX";
        }
        return "UNKNOWN";
    }


    var out = {
        generatedAt: new Date().toISOString(),
        clientVersion: KBEngine.app ? KBEngine.app.clientVersion : "",
        clientScriptVersion: KBEngine.app ? KBEngine.app.clientScriptVersion : "",
        serverVersion: KBEngine.app ? KBEngine.app.serverVersion : "",
        serverScriptVersion: KBEngine.app ? KBEngine.app.serverScriptVersion : "",
        serverProtocolMD5: KBEngine.app ? KBEngine.app.serverProtocolMD5 : "",
        serverEntityDefMD5: KBEngine.app ? KBEngine.app.serverEntityDefMD5 : "",
        // 两个组件各自的协议摘要（loginapp 与 baseapp 不同）
        loginappProtocolMD5: (KBEngine.app && KBEngine.app.protocolMD5ByServer) ? (KBEngine.app.protocolMD5ByServer["loginapp"] || "") : "",
        baseappProtocolMD5: (KBEngine.app && KBEngine.app.protocolMD5ByServer) ? (KBEngine.app.protocolMD5ByServer["baseapp"] || "") : "",
        // 服务端实际下发的别名数量与原始记录（含 SDK 未实现的类型）
        aliasCount: (KBEngine.app && KBEngine.app.rawAliasCount) ? KBEngine.app.rawAliasCount : 0,
        rawAliases: (KBEngine.app && KBEngine.app.rawAliases) ? KBEngine.app.rawAliases.slice() : [],
        datatypes: [],
        messages: { loginapp: [], baseapp: [] },
        clientMessages: [],
        entities: []
    };

    // 类型别名表：服务端要按 name -> id 逐项比对，只输出数字键没有意义。
    // KBEngine.datatype2id 就是权威的「名字 -> utype」正向表。
    // 服务端要求：原始 25 条实体类型记录，含 FIXED_DICT 字段顺序与 ARRAY 元素类型 UID。
    // KBEngine.datatypes 里同时存了数字键（utype）和名字键，这里只遍历数字键，
    // 拿到解析阶段直接读到的原始 utype 与结构。
    var dtObj = KBEngine.datatypes || {};
    for (var dtKey in dtObj)
    {
        if (!/^\d+$/.test(dtKey)) continue;
        var dtRaw = dtObj[dtKey];
        var rec = { utype: parseInt(dtKey, 10), kind: "base" };
        // SDK 未实现的类型（值为 undefined）也要导出，标记为 unsupported，
        // 否则服务端会以为是漏导，无法区分「下发数量」与「运行时数量」。
        if (dtRaw === undefined)
        {
            rec.kind = "unsupported";
            rec.names = [];
            var aliasRec = null;
            var rawList = (KBEngine.app && KBEngine.app.rawAliases) ? KBEngine.app.rawAliases : [];
            for (var ra = 0; ra < rawList.length; ra++)
            {
                if (rawList[ra].utype === rec.utype) { aliasRec = rawList[ra]; break; }
            }
            if (aliasRec) rec.names = [aliasRec.valname];
            out.datatypes.push(rec);
            continue;
        }
        if (dtRaw == null) continue;
        // 反查这个 utype 对应的所有名字（可能多个别名）
        var names = [];
        for (var nm in dtObj)
        {
            if (/^\d+$/.test(nm)) continue;
            if (dtObj[nm] === dtRaw) names.push(nm);
        }
        rec.names = names;
        // FIXED_DICT：字段定义与顺序
        if (dtRaw.dicttype)
        {
            rec.kind = "FIXED_DICT";
            rec.implementedBy = dtRaw.implementedBy || "";
            rec.fields = [];
            // 用解析时抄下的原始数组：bind() 已把 dicttype 的值换成对象
            if (dtRaw.rawFieldNames)
            {
                for (var fi = 0; fi < dtRaw.rawFieldNames.length; fi++)
                {
                    rec.fields.push({
                        name: dtRaw.rawFieldNames[fi],
                        typeUid: dtRaw.rawFieldUids[fi]
                    });
                }
            }
        }
        // ARRAY：元素类型 UID
        else if (dtRaw.rawElementUid !== undefined)
        {
            rec.kind = "ARRAY";
            rec.elementTypeUid = dtRaw.rawElementUid;
        }
        out.datatypes.push(rec);
    }
    out.datatypes.sort(function (a, b) { return a.utype - b.utype; });

    // 服务端要求：保留原始 argstypes 数字数组（权威），名称仅作参考。
    function rawArgsOf(m)
    {
        var src = (m.rawArgs && m.rawArgs.length) ? m.rawArgs : m.args;
        var out = [];
        if (src && src.length)
        {
            for (var i = 0; i < src.length; i++)
            {
                out.push(typeof src[i] === "number" ? src[i] : -1);
            }
        }
        return out;
    }

    function argsOf(m)
    {
        var args = [];
        var src = m.args || [];
        for (var i = 0; i < src.length; i++)
        {
            args.push(argTypeName(src[i]));
        }
        return args;
    }

    function collectServerMessages(serverName)
    {
        var bucket = KBEngine.messages[serverName];
        var list = [];
        if (bucket == null) return list;
        for (var mid in bucket)
        {
            var m = bucket[mid];
            if (m == null || typeof m !== "object" || m.id === undefined) continue;
            list.push({ id: m.id, name: m.name, length: m.length, argtype: m.argsType, argTypeIds: rawArgsOf(m), argsType: argsOf(m) });
        }
        list.sort(function (a, b) { return a.id - b.id; });
        return list;
    }
    out.messages.loginapp = collectServerMessages("loginapp");
    out.messages.baseapp = collectServerMessages("baseapp");

    for (var cid in KBEngine.clientmessages)
    {
        var cm = KBEngine.clientmessages[cid];
        if (cm == null || typeof cm !== "object" || cm.id === undefined) continue;
        out.clientMessages.push({ id: cm.id, name: cm.name, length: cm.length, argtype: cm.argsType, argTypeIds: rawArgsOf(cm), argsType: argsOf(cm) });
    }
    out.clientMessages.sort(function (a, b) { return a.id - b.id; });

    // moduledefs 同时以 name 和 utype 为键注册，先建 name -> utype 反查表
    var entityUtypes = {};
    for (var mk0 in KBEngine.moduledefs)
    {
        if (!/^\d+$/.test(mk0)) continue;
        var mod0 = KBEngine.moduledefs[mk0];
        if (mod0 && mod0.name) entityUtypes[mod0.name] = parseInt(mk0, 10);
    }

    var modSeen = {};
    for (var mkey in KBEngine.moduledefs)
    {
        var mod = KBEngine.moduledefs[mkey];
        if (mod == null || typeof mod !== "object" || !mod.name) continue;
        if (modSeen[mod.name]) continue;
        modSeen[mod.name] = true;

        var entity = {
            name: mod.name,
            // 实体自身的 utype（客户端不直接存，从 moduledefs 的映射里反查）
            utype: entityUtypes[mod.name] !== undefined ? entityUtypes[mod.name] : -1,
            usePropertyDescrAlias: !!mod.usePropertyDescrAlias,
            propertys: [], clientMethods: [], baseMethods: [], cellMethods: []
        };

        for (var pkey in mod.propertys)
        {
            var p = mod.propertys[pkey];
            if (!p || p.length < 7) continue;
            if (String(p[2]) !== String(pkey)) continue;
            // typeUid 取解析阶段直接读到的原始 UINT16（savedata 第 8 位），
            // 不做 datatype2id 反查——实体类型 UID 与消息参数类型是两套编号。
            var pTypeUid = (p.length >= 8) ? p[7] : -1;
            entity.propertys.push({
                utype: p[0], aliasID: p[1], name: p[2],
                defaultVal: fixEncoding(p[3]), type: typeName(p[4]),
                typeUid: pTypeUid,
                flags: p[6]
            });
        }
        entity.propertys.sort(function (a, b) { return a.utype - b.utype; });

        function collectMethods(map)
        {
            var list = [];
            for (var mk in map)
            {
                var mv = map[mk];
                if (!mv || mv.length < 4) continue;
                if (String(mv[2]) !== String(mk)) continue;
                var margs = [];
                if (mv[3] && mv[3].length)
                {
                    for (var mi = 0; mi < mv[3].length; mi++) margs.push(typeName(mv[3][mi]));
                }
                // 服务端要求保留参数类型 ID；rawArgs 在部分路径不可用，
                // 这里从已绑定函数反查不到 id，就用 datatype2id 回查名称再取 id。
                // 参数 UID 取解析阶段保存的原始数组（savedata 第 5 位），不做名称反查。
                var margIds = (mv.length >= 5 && mv[4]) ? mv[4].slice() : [];
                list.push({ utype: mv[0], aliasID: mv[1], name: mv[2], argTypeIds: margIds, argTypes: margs });
            }
            list.sort(function (a, b) { return a.utype - b.utype; });
            return list;
        }
        entity.clientMethods = collectMethods(mod.methods);
        entity.baseMethods = collectMethods(mod.base_methods);
        entity.cellMethods = collectMethods(mod.cell_methods);
        out.entities.push(entity);
    }

    var fixedDictCount = 0, arrayCount = 0;
    for (var di = 0; di < out.datatypes.length; di++)
    {
        if (out.datatypes[di].kind === "FIXED_DICT") fixedDictCount++;
        else if (out.datatypes[di].kind === "ARRAY") arrayCount++;
    }
    out.summary = {
        datatypes: out.datatypes.length,
        fixedDicts: fixedDictCount,
        arrays: arrayCount,
        loginappMessages: out.messages.loginapp.length,
        baseappMessages: out.messages.baseapp.length,
        clientMessages: out.clientMessages.length,
        entities: out.entities.length,
        totalPropertys: out.entities.reduce(function (n, e) { return n + e.propertys.length; }, 0),
        totalMethods: out.entities.reduce(function (n, e) {
            return n + e.clientMethods.length + e.baseMethods.length + e.cellMethods.length;
        }, 0)
    };

    return JSON.stringify(out, null, 2);
};

KBEngine.__downloadProtocol = function ()
{
    var text = KBEngine.__dumpProtocol();
    var md5Part = "unknown";
    try { md5Part = (JSON.parse(text).serverProtocolMD5 || "unknown").slice(0, 8); } catch (e) {}
    var filename = "kb-protocol-" + md5Part + ".json";

    if (typeof document !== "undefined" && document.createElement)
    {
        var blob = new Blob([text], { type: "application/json" });
        var url = URL.createObjectURL(blob);
        var a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
        console.log("[协议表] 已触发下载: " + filename);
        return filename;
    }

    console.log("[协议表] 当前环境不支持下载，请用 KBEngine.__dumpProtocol() 手动复制");
    return null;
};

console.log("[协议表] 导出已就绪：KBEngine.__downloadProtocol()");

// 自动导出开关：设为 true 后，实体定义加载完成（即协议表完整）时自动打印。
// 仅在需要导出协议表时临时打开，正常游戏保持 false，避免刷屏。
KBEngine.__AUTO_DUMP_PROTOCOL = false;
KBEngine.__AUTO_DUMP_CHUNK = 1500;


// ---------------------------------------------------------------------------
// 协议表分块打印（给调试版用：F12 控制台直接复制）
//
// 一次性 console.log 大 JSON 会被浏览器折叠/截断，
// 这里按固定长度分块，每块带序号，方便整段复制后拼接。
//
// 用法：KBEngine.__printProtocol()
// 提示：打印前先在控制台执行一次，确保已登录进大厅（baseapp 协议才完整）。
// ---------------------------------------------------------------------------
KBEngine.__printProtocol = function (chunkSize)
{
    var size = chunkSize || 2000;
    var text;
    try
    {
        text = KBEngine.__dumpProtocol();
    }
    catch (error)
    {
        console.error("[协议表] 生成失败: " + error);
        return null;
    }

    var total = Math.ceil(text.length / size);
    console.log("========== 协议表开始 ==========");
    console.log("[协议表] 总长度=" + text.length + " 分块数=" + total + " 每块=" + size);
    console.log("[协议表] 协议MD5=" + (KBEngine.app ? KBEngine.app.serverProtocolMD5 : "") +
                " 实体MD5=" + (KBEngine.app ? KBEngine.app.serverEntityDefMD5 : ""));
    for (var i = 0; i < total; i++)
    {
        var part = text.substr(i * size, size);
        var idx = String(i).padStart(4, "0");
        console.log("[协议表" + idx + "]" + part);
    }
    console.log("[协议表] 结束，共 " + total + " 块");
    console.log("========== 协议表结束 ==========");
    return { length: text.length, chunks: total };
};

// ============================================================================
// 静态协议表（L1）—— 已停用，仅保留代码/参考表备用
// 2026-12-23 决策：恢复 KBEngine 原生的服务器动态下发，避免维护/重编静态表。
// 当前 __USE_STATIC_PROTOCOL=false：连接时向服务器 importClientMessages / importClientEntityDef 读取协议；
// 下方内嵌 raw 不参与运行，发布脱敏脚本会将其清理；协议更新无需再改客户端静态表。
//
// 目的：替代 KBEngine 连接时下发的三个动态协议导入
//   Loginapp::importClientMessages
//   Baseapp::importClientMessages
//   Baseapp::importClientEntityDef
//
// 约束（服务端 2026-12-14 复验结论）：
//   1. 保留 25 条原始记录，只注册 22 个可用类型；UID 14/15/16 为 unsupported，
//      保留原编号，不将 17-25 前移，也不替换为消息参数 ID 10；
//   2. 消息按导出时的 argtype 原值分派，按 length 判断变长，不据此修改发送逻辑；
//   3. 初始化顺序：基础类型 → 别名 → 字典/数组 → 实体引用。
//
// 关闭方式：把 KBEngine.__USE_STATIC_PROTOCOL 置 false，即回落到动态下发（当前即关闭状态）。
// ============================================================================
KBEngine.__USE_STATIC_PROTOCOL = false;

// 网络诊断开关：打印每条收发的 msgId 与字节数。
// 排查握手/分片问题时置 true；正常游戏保持 false，否则每帧都会刷屏。
// 连接关闭原因（含 close code）始终打印，不受此开关影响。
KBEngine.__DIAG_NET = false;


KBEngine.__STATIC_PROTOCOL_RAW = null;
// ==== STATIC_PROTOCOL_BEGIN (自动生成，勿手改) ====
// 来源：docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json
// types  {u:utype, k:kind, f:[字段名,类型UID], e:元素UID, i:implementedBy}
// aliases[utype, name, valname]  —— name 是原始类型名，valname 是别名
// msgs   [id, name, length, argtype, argTypeIds]
// props  [utype, aliasID, name, defaultVal, typeUid, flags]
// meths  [utype, aliasID, name, argTypeIds]
KBEngine.__STATIC_PROTOCOL_RAW = "{\"protocolMD5\":\"ABE51B27BDD8C0EE47267D5910FD3AA5\",\"loginappMD5\":\"ECE2B843140F9B0F9783576F8198A772\",\"baseappMD5\":\"ABE51B27BDD8C0EE47267D5910FD3AA5\",\"entityDefMD5\":\"E38850871521C4A1100734885CFB6E32\",\"types\":[{\"u\":1,\"k\":\"base\"},{\"u\":2,\"k\":\"base\"},{\"u\":3,\"k\":\"base\"},{\"u\":4,\"k\":\"base\"},{\"u\":5,\"k\":\"base\"},{\"u\":6,\"k\":\"base\"},{\"u\":7,\"k\":\"base\"},{\"u\":8,\"k\":\"base\"},{\"u\":9,\"k\":\"base\"},{\"u\":10,\"k\":\"base\"},{\"u\":11,\"k\":\"base\"},{\"u\":12,\"k\":\"base\"},{\"u\":13,\"k\":\"base\"},{\"u\":14,\"k\":\"unsupported\"},{\"u\":15,\"k\":\"unsupported\"},{\"u\":16,\"k\":\"unsupported\"},{\"u\":17,\"k\":\"base\"},{\"u\":18,\"k\":\"base\"},{\"u\":19,\"k\":\"base\"},{\"u\":20,\"k\":\"base\"},{\"u\":21,\"k\":\"base\"},{\"u\":22,\"k\":\"FIXED_DICT\",\"f\":[[\"id\",7],[\"name\",10],[\"rooms_count\",7],[\"players_count\",7]],\"i\":\"\"},{\"u\":23,\"k\":\"ARRAY\",\"e\":22},{\"u\":24,\"k\":\"FIXED_DICT\",\"f\":[[\"id\",7],[\"name\",10],[\"players_count\",7],[\"state\",7]],\"i\":\"\"},{\"u\":25,\"k\":\"ARRAY\",\"e\":24}],\"aliases\":[[1,\"UINT8\",\"BOOL\"],[2,\"UINT16\",\"UINT16\"],[3,\"UINT64\",\"UID\"],[4,\"UINT32\",\"ENTITY_UTYPE\"],[5,\"INT8\",\"INT8\"],[6,\"INT16\",\"INT16\"],[7,\"INT32\",\"ENTITY_ID\"],[8,\"INT64\",\"INT64\"],[9,\"STRING\",\"STRING\"],[10,\"UNICODE\",\"UNICODE\"],[11,\"FLOAT\",\"FLOAT\"],[12,\"DOUBLE\",\"DOUBLE\"],[13,\"PYTHON\",\"UID1\"],[14,\"PY_DICT\",\"PY_DICT\"],[15,\"PY_TUPLE\",\"PY_TUPLE\"],[16,\"PY_LIST\",\"PY_LIST\"],[17,\"ENTITYCALL\",\"MAILBOX\"],[18,\"BLOB\",\"BLOB\"],[19,\"VECTOR2\",\"VECTOR2\"],[20,\"VECTOR3\",\"DIRECTION3D\"],[21,\"VECTOR4\",\"VECTOR4\"],[22,\"FIXED_DICT\",\"HALL_INFOS\"],[23,\"ARRAY\",\"HALL_INFOS_LIST\"],[24,\"FIXED_DICT\",\"ROOM_INFOS\"],[25,\"ARRAY\",\"ROOM_INFOS_LIST\"]],\"loginapp\":[[2,\"Loginapp_reqCreateAccount\",-1,0,[]],[3,\"Loginapp_login\",-1,0,[]],[4,\"Loginapp_hello\",-1,0,[]],[5,\"Loginapp_importClientMessages\",0,0,[]],[6,\"Loginapp_reqCreateMailAccount\",-1,0,[]],[7,\"Loginapp_importClientSDK\",-1,0,[]],[8,\"Loginapp_importServerErrorsDescr\",0,0,[]],[11,\"Loginapp_onClientActiveTick\",0,0,[]],[12,\"Loginapp_reqAccountResetPassword\",-1,0,[1]]],\"baseapp\":[[24,\"Baseapp_logoutBaseapp\",12,0,[5,8]],[27,\"Baseapp_onUpdateDataFromClient\",-1,-1,[]],[28,\"Baseapp_onUpdateDataFromClientForControlledEntity\",-1,-1,[]],[50,\"Baseapp_reqAccountBindEmail\",-1,0,[8,1,1]],[53,\"Baseapp_reqAccountNewPassword\",-1,0,[8,1,1]],[57,\"Entity_forwardEntityMessageToCellappFromClient\",-1,-1,[]],[200,\"Baseapp_hello\",-1,-1,[]],[202,\"Baseapp_loginBaseapp\",-1,0,[1,1]],[204,\"Baseapp_reloginBaseapp\",-1,0,[1,1,5,8]],[205,\"Baseapp_onRemoteCallCellMethodFromClient\",-1,-1,[]],[206,\"Baseapp_onClientActiveTick\",0,0,[]],[207,\"Baseapp_importClientMessages\",0,0,[]],[208,\"Baseapp_importClientEntityDef\",0,0,[]],[302,\"Entity_onRemoteMethodCall\",-1,-1,[]]],\"client\":[[8,\"Client_onReloginBaseappFailed\",2,0,[3]],[9,\"Client_onEntityLeaveWorldOptimized\",-1,-1,[]],[10,\"Client_onRemoteMethodCallOptimized\",-1,-1,[]],[11,\"Client_onUpdatePropertysOptimized\",-1,-1,[]],[12,\"Client_onSetEntityPosAndDir\",-1,-1,[]],[13,\"Client_onUpdateBasePos\",12,0,[13,13,13]],[14,\"Client_onUpdateBaseDir\",-1,-1,[]],[15,\"Client_onUpdateBasePosXZ\",8,0,[13,13]],[16,\"Client_onUpdateData\",-1,-1,[]],[17,\"Client_onUpdateData_ypr\",-1,-1,[]],[18,\"Client_onUpdateData_yp\",-1,-1,[]],[19,\"Client_onUpdateData_yr\",-1,-1,[]],[20,\"Client_onUpdateData_pr\",-1,-1,[]],[21,\"Client_onUpdateData_y\",-1,-1,[]],[22,\"Client_onUpdateData_p\",-1,-1,[]],[23,\"Client_onUpdateData_r\",-1,-1,[]],[24,\"Client_onUpdateData_xz\",-1,-1,[]],[25,\"Client_onUpdateData_xz_ypr\",-1,-1,[]],[26,\"Client_onUpdateData_xz_yp\",-1,-1,[]],[27,\"Client_onUpdateData_xz_yr\",-1,-1,[]],[28,\"Client_onUpdateData_xz_pr\",-1,-1,[]],[29,\"Client_onUpdateData_xz_y\",-1,-1,[]],[30,\"Client_onUpdateData_xz_p\",-1,-1,[]],[31,\"Client_onUpdateData_xz_r\",-1,-1,[]],[32,\"Client_onUpdateData_xyz\",-1,-1,[]],[33,\"Client_onUpdateData_xyz_ypr\",-1,-1,[]],[34,\"Client_onUpdateData_xyz_yp\",-1,-1,[]],[35,\"Client_onUpdateData_xyz_yr\",-1,-1,[]],[36,\"Client_onUpdateData_xyz_pr\",-1,-1,[]],[37,\"Client_onUpdateData_xyz_y\",-1,-1,[]],[38,\"Client_onUpdateData_xyz_p\",-1,-1,[]],[39,\"Client_onUpdateData_xyz_r\",-1,-1,[]],[40,\"Client_onUpdateData_ypr_optimized\",-1,-1,[]],[41,\"Client_onUpdateData_yp_optimized\",-1,-1,[]],[42,\"Client_onUpdateData_yr_optimized\",-1,-1,[]],[43,\"Client_onUpdateData_pr_optimized\",-1,-1,[]],[44,\"Client_onUpdateData_y_optimized\",-1,-1,[]],[45,\"Client_onUpdateData_p_optimized\",-1,-1,[]],[46,\"Client_onUpdateData_r_optimized\",-1,-1,[]],[47,\"Client_onUpdateData_xz_optimized\",-1,-1,[]],[48,\"Client_onUpdateData_xz_ypr_optimized\",-1,-1,[]],[49,\"Client_onUpdateData_xz_yp_optimized\",-1,-1,[]],[50,\"Client_onUpdateData_xz_yr_optimized\",-1,-1,[]],[51,\"Client_onUpdateData_xz_pr_optimized\",-1,-1,[]],[52,\"Client_onUpdateData_xz_y_optimized\",-1,-1,[]],[53,\"Client_onUpdateData_xz_p_optimized\",-1,-1,[]],[54,\"Client_onUpdateData_xz_r_optimized\",-1,-1,[]],[55,\"Client_onUpdateData_xyz_optimized\",-1,-1,[]],[56,\"Client_onUpdateData_xyz_ypr_optimized\",-1,-1,[]],[57,\"Client_onUpdateData_xyz_yp_optimized\",-1,-1,[]],[58,\"Client_onUpdateData_xyz_yr_optimized\",-1,-1,[]],[59,\"Client_onUpdateData_xyz_pr_optimized\",-1,-1,[]],[60,\"Client_onUpdateData_xyz_y_optimized\",-1,-1,[]],[61,\"Client_onUpdateData_xyz_p_optimized\",-1,-1,[]],[62,\"Client_onUpdateData_xyz_r_optimized\",-1,-1,[]],[63,\"Client_onImportServerErrorsDescr\",-1,-1,[]],[64,\"Client_onImportClientSDK\",-1,-1,[]],[65,\"Client_initSpaceData\",-1,-1,[]],[66,\"Client_setSpaceData\",-1,0,[4,1,1]],[67,\"Client_delSpaceData\",-1,0,[4,1]],[68,\"Client_onReqAccountResetPasswordCB\",2,0,[3]],[69,\"Client_onReqAccountBindEmailCB\",2,0,[3]],[70,\"Client_onReqAccountNewPasswordCB\",2,0,[3]],[71,\"Client_onReloginBaseappSuccessfully\",-1,-1,[]],[72,\"Client_onAppActiveTickCB\",0,0,[]],[501,\"Client_onCreateAccountResult\",-1,-1,[]],[502,\"Client_onLoginSuccessfully\",-1,-1,[]],[503,\"Client_onLoginFailed\",-1,-1,[]],[504,\"Client_onCreatedProxies\",-1,0,[5,8,1]],[505,\"Client_onLoginBaseappFailed\",2,0,[3]],[506,\"Client_onRemoteMethodCall\",-1,-1,[]],[507,\"Client_onEntityEnterWorld\",-1,-1,[]],[508,\"Client_onEntityLeaveWorld\",4,0,[8]],[509,\"Client_onEntityEnterSpace\",-1,-1,[]],[510,\"Client_onEntityLeaveSpace\",4,0,[8]],[511,\"Client_onUpdatePropertys\",-1,-1,[]],[512,\"Client_onEntityDestroyed\",4,0,[8]],[514,\"Client_onStreamDataStarted\",-1,0,[7,4,1]],[515,\"Client_onStreamDataRecv\",-1,-1,[]],[516,\"Client_onStreamDataCompleted\",2,0,[7]],[517,\"Client_onKicked\",2,0,[3]],[518,\"Client_onImportClientMessages\",-1,-1,[]],[519,\"Client_onImportClientEntityDef\",-1,-1,[]],[521,\"Client_onHelloCB\",-1,-1,[]],[522,\"Client_onScriptVersionNotMatch\",-1,-1,[]],[523,\"Client_onVersionNotMatch\",-1,-1,[]],[524,\"Client_onControlEntity\",5,0,[8,6]]],\"entities\":[{\"n\":\"Account\",\"u\":1,\"ua\":true,\"p\":[[1,32,\"guuid\",\"init\",10,32],[2,41,\"name\",\"匿名\",10,32],[3,69,\"vip\",\"1\",7,32],[4,29,\"gold\",\"0\",7,32],[5,60,\"stone\",\"0\",7,32],[6,43,\"photo\",\"\",10,32],[7,55,\"sex\",\"male\",10,32],[8,53,\"roomType\",\"\",10,32],[9,51,\"roomID\",\"0\",7,32],[10,50,\"roomCreater\",\"\",10,32],[11,52,\"roomSetting\",\"\",10,32],[12,33,\"hallID\",\"\",7,32],[13,38,\"ip\",\"\",10,32],[15,63,\"totoal_round_count\",\"0\",7,32],[16,40,\"level\",\"0\",7,32],[19,4,\"agentID\",\"\",10,32],[26,56,\"share_count\",\"0\",5,32],[27,12,\"anti_theft_on\",\"0\",5,32],[29,57,\"share_info\",\"disable\",10,32],[30,27,\"custom_id\",\"\",10,32],[31,24,\"club_make\",\"\",10,32],[32,22,\"club_join\",\"\",10,32],[33,20,\"club_gold\",\"{}\",10,32],[34,25,\"club_make2\",\"\",10,32],[35,23,\"club_join2\",\"\",10,32],[36,21,\"club_gold2\",\"{}\",10,32],[37,47,\"reg_time\",\"1977-01-01\",10,32],[38,59,\"shell\",\"0\",7,32],[42,31,\"gps\",\"\",10,32],[43,19,\"client_version\",\"\",10,32],[44,36,\"invitation_code\",\"\",10,32],[45,37,\"invitation_date\",\"\",10,32],[46,58,\"share_stone\",\"0\",7,32],[47,48,\"remark\",\"\",10,32],[48,3,\"action_stats\",\"0,0,0,0,0,0\",10,32],[49,26,\"club_manage\",\"\",10,32],[50,64,\"union_manage\",\"\",10,32],[51,54,\"score_type\",\"\",10,32],[52,34,\"hongli\",\"0\",7,32],[53,10,\"all_hongli\",\"0\",7,32],[54,67,\"use_hongli\",\"0\",7,32],[55,35,\"hongli2\",\"0\",7,32],[56,11,\"all_hongli2\",\"0\",7,32],[57,68,\"use_hongli2\",\"0\",7,32],[59,61,\"super_percent\",\"0\",7,32],[60,15,\"big_percent\",\"0\",7,32],[61,30,\"gold2\",\"0\",7,32],[62,5,\"agentID2\",\"\",10,32],[63,6,\"agentID3\",\"\",10,32],[64,7,\"agentIDX\",\"\",10,32],[65,13,\"bigAgentID\",\"\",10,32],[66,14,\"bigAgentID2\",\"\",10,32],[67,62,\"supperAgentID\",\"\",10,32],[68,16,\"chiefAgentID\",\"\",10,32],[69,70,\"wxID\",\"\",10,32],[72,18,\"client_status\",\"\",10,32],[73,45,\"playcount_status\",\"\",10,32],[74,44,\"playcount_count\",\"\",10,32],[75,49,\"role\",\"新玩家\",10,32],[76,39,\"jiangli\",\"0\",7,32],[77,46,\"player_setting\",\"\",10,32],[78,28,\"fenhong\",\"0\",7,32],[79,9,\"all_fenhong\",\"0\",7,32],[80,66,\"use_fenhong\",\"0\",7,32],[81,17,\"client_prop\",\"\",10,32],[82,42,\"paper\",\"0\",7,32],[83,8,\"all_choujiang\",\"0\",7,32],[84,65,\"use_choujiang\",\"0\",7,32],[40000,0,\"position\",\"\",20,4],[40001,1,\"direction\",\"\",20,4],[40002,2,\"spaceID\",\"\",4,2]],\"cm\":[[107,17,\"onGetHallsCount\",[7]],[108,7,\"onEnumHalls\",[23]],[109,8,\"onEnumRooms\",[25]],[110,39,\"onSay\",[7]],[111,25,\"onHeart\",[7]],[112,47,\"onTalk\",[7]],[113,11,\"onExec\",[7]],[114,41,\"onSetProperty\",[7]],[115,6,\"onEnterRoom\",[7,7]],[116,30,\"onMessage\",[10,10]],[117,33,\"onPlayerList\",[7]],[118,1,\"onAccountList\",[7]],[119,28,\"onJoin\",[7]],[120,37,\"onReady\",[7]],[121,44,\"onStart\",[7]],[122,45,\"onStop\",[7]],[123,46,\"onTake\",[7,10]],[124,49,\"onThrow\",[7,10]],[125,31,\"onPass\",[7,10]],[126,3,\"onChi\",[7,10]],[127,32,\"onPeng\",[7,10]],[128,2,\"onCheck\",[7,10]],[129,26,\"onHu\",[7,10]],[130,13,\"onGang\",[7,10]],[131,16,\"onGetFullMessage\",[7]],[132,51,\"onTing\",[7,10]],[133,35,\"onQue\",[7,10]],[134,48,\"onTao\",[7,10]],[135,21,\"onGetRoundScore\",[7]],[136,23,\"onGetTotalScore\",[7]],[137,14,\"onGetCreatedRoom\",[7,7]],[138,9,\"onExChange\",[7]],[139,15,\"onGetExchangeInfo\",[7]],[140,34,\"onQiang\",[7,10]],[141,36,\"onRaise\",[7,10]],[142,50,\"onThrow2\",[7,10]],[143,20,\"onGetReturnedRoom\",[7,7]],[144,18,\"onGetIncomeInfo\",[7]],[145,40,\"onSetLeveAndAgent\",[7,10]],[146,19,\"onGetLevelAccount\",[7]],[147,42,\"onSetSystemOptimize\",[7,10]],[148,22,\"onGetSystemOptimize\",[7]],[149,29,\"onLeaveRoom\",[7]],[150,4,\"onCompare\",[7,10]],[151,43,\"onShow\",[7,10]],[152,5,\"onDeal\",[7,10]],[153,24,\"onHallCommand\",[7,10]],[154,38,\"onRoomCommand\",[7,10]],[155,12,\"onGameCommand\",[7,10]],[156,0,\"onAccountCommand\",[7,10]],[157,27,\"onHuan\",[7,10]],[158,10,\"onExChange3\",[7,10,10,10]]],\"bm\":[[1,-1,\"reqGetHallsCount\",[]],[2,-1,\"reqEnumHalls\",[]],[3,-1,\"reqEnumRooms\",[7,10]],[4,-1,\"reqEnterHall\",[7]],[5,-1,\"reqLeaveHall\",[]],[6,-1,\"reqEnterRoom\",[10,7,10]],[8,-1,\"reqLeaveRoom\",[]],[10,-1,\"reqStartGame\",[]],[11,-1,\"reqStopGame\",[]],[12,-1,\"reqExec\",[10]],[14,-1,\"reqGetFullMessage\",[]],[16,-1,\"reqJoin\",[]],[17,-1,\"reqStart\",[]],[19,-1,\"reqStop\",[]],[21,-1,\"reqThrow\",[7,7,10]],[23,-1,\"reqTake\",[10]],[25,-1,\"reqPass\",[10]],[27,-1,\"reqChi\",[7,7,7,10]],[29,-1,\"reqPeng\",[10]],[31,-1,\"reqGang\",[7,7,10]],[33,-1,\"reqCheck\",[10]],[35,-1,\"reqHu\",[10]],[37,-1,\"reqTing\",[10]],[39,-1,\"reqQue\",[7,10]],[41,-1,\"reqSetProperty\",[10,10]],[42,-1,\"reqReady\",[]],[43,-1,\"reqSay\",[10]],[44,-1,\"reqHeart\",[10]],[45,-1,\"reqPlayerList\",[]],[46,-1,\"reqAccountList\",[]],[47,-1,\"reqCharge\",[7]],[56,-1,\"reqGetRoundScore\",[7]],[57,-1,\"reqGetTotalScore\",[10]],[58,-1,\"reqTao\",[7,10]],[60,-1,\"reqGetCreatedRoom\",[]],[62,-1,\"reqExChange\",[10,7]],[63,-1,\"reqGetExchangeInfo\",[7]],[65,-1,\"reqQiang\",[10,10]],[67,-1,\"reqRaise\",[10,10]],[69,-1,\"reqThrow2\",[10,10]],[74,-1,\"reqGetReturnedRoom\",[]],[76,-1,\"reqGetIncomeInfo\",[7]],[79,-1,\"reqGetLevelAccount\",[10,7,7,7]],[81,-1,\"reqGetSystemOptimize\",[10,10,7,7]],[84,-1,\"reqShare\",[10]],[85,-1,\"reqCompare\",[10,10]],[87,-1,\"reqShow\",[10,10]],[90,-1,\"reqExChange2\",[10,7,10]],[91,-1,\"reqDeal\",[10,10]],[94,-1,\"reqHallCommand\",[10,10]],[96,-1,\"reqRoomCommand\",[10,10]],[98,-1,\"reqGameCommand\",[10,10]],[101,-1,\"reqAccountCommand\",[10,10]],[104,-1,\"reqExChange3\",[10,7,10]],[105,-1,\"reqHuan\",[10,10]]],\"clm\":[]}]}";
// ==== STATIC_PROTOCOL_END ====

// 静态表解析缓存
KBEngine.__staticTable = null;

// 静态表是否已装载完成
KBEngine.__staticReady = false;

// 摘要校验失败时的标记（供 UI 提示升级）
KBEngine.__staticMD5Mismatch = false;

/**
 * 取静态表数据（惰性解析一次）。
 * @returns {object|null} 解析失败或未启用时返回 null。
 */
KBEngine.__getStaticTable = function ()
{
    if (KBEngine.__staticTable != null)
        return KBEngine.__staticTable;

    if (!KBEngine.__USE_STATIC_PROTOCOL)
        return null;

    // 原生构建：协议表由原生层提供（native/gateway 编译进 so），
    // JS 内不再保存明文。网页调试走下面的 __STATIC_PROTOCOL_RAW。
    var raw = KBEngine.__STATIC_PROTOCOL_RAW;
    if ((raw == null || raw === "") && typeof KBEngine.__nativeTableProvider === "function")
    {
        try
        {
            raw = KBEngine.__nativeTableProvider();
        }
        catch (error)
        {
            console.error("[静态协议表] 原生提供者失败: " + error);
            raw = null;
        }
    }
    if (raw == null || raw === "")
        return null;

    try
    {
        KBEngine.__staticTable = JSON.parse(raw);
    }
    catch (error)
    {
        console.error("[静态协议表] 解析失败: " + error);
        KBEngine.__staticTable = null;
        return null;
    }
    return KBEngine.__staticTable;
};

/**
 * 装载静态协议表。
 *
 * 幂等：重复调用直接返回。必须在连接建立前调用一次，
 * 装载成功后三处动态导入会被跳过。
 *
 * @returns {boolean} 是否处于静态模式。
 */
KBEngine.__initStaticProtocol = function ()
{
    if (KBEngine.__staticReady)
        return true;

    var table = KBEngine.__getStaticTable();
    if (table == null)
        return false;

    var app = KBEngine.app;
    if (app == null)
    {
        console.error("[静态协议表] app 未初始化，无法装载");
        return false;
    }

    // ---- 步骤 1：消息表（必须先于别名处理，保证 bindReader 用 SDK 原始 datatype2id） ----
    function registerMessages(list, serverName)
    {
        for (var mi = 0; mi < list.length; mi++)
        {
            var m = list[mi];
            var msgId = m[0], msgName = m[1], msgLen = m[2], argtype = m[3], argIds = m[4];
            var handler = null;
            var isClientMethod = msgName.indexOf("Client_") >= 0;
            if (isClientMethod)
            {
                handler = app[msgName];
                if (handler == null || handler == undefined)
                {
                    // 逐条告警会刷屏（本项目有 20+ 条未实现的 Client_ 方法），
                    // 改为只累计数量，装载结束时汇总一条。
                    if (KBEngine.__staticMissingHandlers == null)
                        KBEngine.__staticMissingHandlers = [];
                    KBEngine.__staticMissingHandlers.push(msgName + "/" + msgId);
                    handler = null;
                }
            }
            var msg = new KBEngine.Message(msgId, msgName, msgLen, argtype, argIds.slice(), handler);
            KBEngine.messages[msgName] = msg;
            // 与动态解析保持一致：Client_ 前缀一律进 clientmessages（与 handler 是否存在无关），
            // 其余进按 server 划分的 id 分表。
            if (isClientMethod)
            {
                KBEngine.clientmessages[msgId] = msg;
            }
            else if (serverName != null)
            {
                if (KBEngine.messages[serverName] == null)
                    KBEngine.messages[serverName] = {};
                KBEngine.messages[serverName][msgId] = msg;
            }
        }
    }
    registerMessages(table.loginapp, "loginapp");
    registerMessages(table.baseapp, "baseapp");
    registerMessages(table.client, null);

    // ---- 步骤 2：基础类型与别名（复现动态 importAlias，会覆盖 datatype2id） ----
    // 严格复现 KBEngine 动态 importAlias 的行为：
    //   datatypes[valname] = datatypes[name];
    //   datatypes[utype]   = datatypes[valname];
    //   datatype2id[valname] = utype;
    // 注意：name 是原始类型名（UINT8/INT32...），valname 是服务端注册的别名（BOOL/ENTITY_ID...），
    // 两者不能混用，否则会覆盖 datatype2id 里 SDK 硬编码的消息参数类型映射。
    var dtObj = KBEngine.datatypes;
    var d2id = KBEngine.datatype2id;

    // utype -> kind 查表
    var kindOf = {};
    for (var ki = 0; ki < table.types.length; ki++)
        kindOf[table.types[ki].u] = table.types[ki].k;

    var unsupported = [];
    for (var ai = 0; ai < table.aliases.length; ai++)
    {
        var uT = table.aliases[ai][0];
        var aName = table.aliases[ai][1];
        var aVal = table.aliases[ai][2];
        var kind = kindOf[uT];

        if (kind === "FIXED_DICT" || kind === "ARRAY")
            continue;   // 由步骤 2 构造

        if (kind === "unsupported")
        {
            // SDK 无实现：保留 utype 与名字记录，不注册类型对象
            unsupported.push({ utype: uT, name: aVal });
            d2id[aVal] = uT;
            continue;
        }

        // 基础类型：从 SDK 自带对象取
        var baseObj = dtObj[aName];
        if (baseObj == null)
        {
            KBEngine.WARNING_MSG("[静态协议表] 基础类型缺失: " + aName + " (utype " + uT + ")");
            continue;
        }
        dtObj[aVal] = baseObj;
        dtObj[uT] = baseObj;
        // 只写 valname，不写 name —— 与动态行为一致，避免覆盖消息参数映射
        d2id[aVal] = uT;
    }

    // ---- 步骤 3：字典与数组（依赖步骤 2 的类型对象）----
    var pendingBind = [];
    for (var k = 0; k < table.types.length; k++)
    {
        var td = table.types[k];
        if (td.k === "FIXED_DICT")
        {
            var dict = new KBEngine.DATATYPE_FIXED_DICT();
            dict.implementedBy = td.i || "";
            for (var fi = 0; fi < (td.f || []).length; fi++)
            {
                dict.dicttype[td.f[fi][0]] = td.f[fi][1];
            }
            dtObj[td.u] = dict;
            d2id[td.n] = td.u;
            pendingBind.push(dict);
        }
        else if (td.k === "ARRAY")
        {
            var arr = new KBEngine.DATATYPE_ARRAY();
            arr.type = td.e;
            dtObj[td.u] = arr;
            d2id[td.n] = td.u;
            pendingBind.push(arr);
        }
    }
    // 字典/数组的字段类型此时才齐全，统一 bind
    for (var b = 0; b < pendingBind.length; b++)
    {
        if (typeof pendingBind[b].bind === "function")
            pendingBind[b].bind();
    }

    // ---- 步骤 4：实体定义 ----
    for (var ei = 0; ei < table.entities.length; ei++)
    {
        var ent = table.entities[ei];
        var modName = ent.n;
        var modUtype = ent.u;

        var modDefs = {};
        modDefs["name"] = modName;
        modDefs["propertys"] = {};
        modDefs["methods"] = {};
        modDefs["base_methods"] = {};
        modDefs["cell_methods"] = {};
        modDefs["usePropertyDescrAlias"] = !!ent.ua;
        modDefs["useMethodDescrAlias"] = true;

        var Class = KBEngine[modName];

        // 属性：[utype, aliasID, name, defaultVal, typeUid, flags]
        for (var pi = 0; pi < ent.p.length; pi++)
        {
            var p = ent.p[pi];
            var pName = p[2];
            var setmethod = null;
            if (Class != undefined && Class.prototype != null)
            {
                setmethod = Class.prototype["set_" + pName];
                if (setmethod == undefined)
                    setmethod = null;
            }
            var saved = [p[0], p[1], pName, p[3], dtObj[p[4]], setmethod, p[5], p[4]];
            modDefs.propertys[pName] = saved;
            if (p[1] != -1)
                modDefs.propertys[p[1]] = saved;
            else
                modDefs.propertys[p[0]] = saved;
        }

        // 方法：client / base / cell
        function regMethods(list, target)
        {
            for (var xi = 0; xi < list.length; xi++)
            {
                var mm = list[xi];
                var mName = mm[2];
                var argObjs = [];
                for (var ai = 0; ai < mm[3].length; ai++)
                    argObjs.push(dtObj[mm[3][ai]]);
                var s = [mm[0], mm[1], mName, argObjs, mm[3].slice()];
                target[mName] = s;
                if (mm[1] != -1)
                    target[mm[1]] = s;
                else
                    target[mm[0]] = s;
            }
        }
        regMethods(ent.cm, modDefs.methods);
        regMethods(ent.bm, modDefs.base_methods);
        regMethods(ent.clm, modDefs.cell_methods);

        KBEngine.moduledefs[modName] = modDefs;
        if (modUtype > 0)
            KBEngine.moduledefs[modUtype] = modDefs;
    }

    KBEngine.__staticReady = true;
    KBEngine.__staticUnsupported = unsupported;

    console.log("[静态协议表] 装载完成 消息=" +
        (table.loginapp.length + table.baseapp.length + table.client.length) +
        " 类型=" + table.types.length +
        " 未实现=" + unsupported.length +
        " 实体=" + table.entities.length);
    if (KBEngine.__staticMissingHandlers && KBEngine.__staticMissingHandlers.length > 0)
    {
        console.log("[静态协议表] 未注册处理函数的 Client_ 消息 " +
            KBEngine.__staticMissingHandlers.length + " 条：" +
            KBEngine.__staticMissingHandlers.join(", "));
    }
    return true;
};

/**
 * 摘要校验：把本地静态表摘要与服务端 helloCB 下发的摘要比对。
 * 不匹配时置位 __staticMD5Mismatch 并断开，避免带着错误协议进入游戏。
 *
 * @param {string} serverName "loginapp" | "baseapp"
 * @returns {boolean} 是否通过（未启用静态表时恒 true）
 */
KBEngine.__verifyStaticMD5 = function (serverName)
{
    if (!KBEngine.__staticReady)
        return true;

    var table = KBEngine.__getStaticTable();
    if (table == null)
        return true;

    var app = KBEngine.app;
    var expect = (serverName === "loginapp") ? table.loginappMD5 : table.baseappMD5;
    var actual = (app.protocolMD5ByServer && app.protocolMD5ByServer[serverName]) || "";

    if (expect && actual && expect !== actual)
    {
        KBEngine.__staticMD5Mismatch = true;
        KBEngine.ERROR_MSG("[静态协议表] " + serverName + " 协议摘要不匹配");
        KBEngine.ERROR_MSG("  本地=" + expect);
        KBEngine.ERROR_MSG("  服务端=" + actual);
        KBEngine.Event.fire(KBEngine.EventTypes.onProtocolMismatch, serverName);
        return false;
    }

    var eExpect = table.entityDefMD5;
    var eActual = (app.entityDefMD5ByServer && app.entityDefMD5ByServer[serverName]) || "";
    if (serverName === "baseapp" && eExpect && eActual && eExpect !== eActual)
    {
        KBEngine.__staticMD5Mismatch = true;
        KBEngine.ERROR_MSG("[静态协议表] 实体定义摘要不匹配");
        KBEngine.ERROR_MSG("  本地=" + eExpect);
        KBEngine.ERROR_MSG("  服务端=" + eActual);
        KBEngine.Event.fire(KBEngine.EventTypes.onProtocolMismatch, serverName);
        return false;
    }
    return true;
};

// ============================================================================
// 安全网关接入（网页版）
//
// 开关：KBEngine.__USE_GATEWAY
//   false（默认）：直连 KBE，走明文 WS
//   true         ：连安全网关，走 Noise NK + 记录头 + 分片
//
// 说明：网页版没有原生 so，Noise 实现由 assets/scripts/logic/GatewaySocket.ts 提供，
// 原生构建时由 tools/strip_web_gateway.py 删除，改为调用 native/regcore 的 so 实现。
// ============================================================================
KBEngine.__USE_GATEWAY = false;

KBEngine.__gatewayConfig = null;

/** 由业务层注入的网关配置 */
KBEngine.__setGatewayConfig = function (cfg)
{
    KBEngine.__gatewayConfig = cfg;
    KBEngine.__USE_GATEWAY = !!(cfg && cfg.enabled);
    KBEngine.INFO_MSG("[网关] " + (KBEngine.__USE_GATEWAY ? "已启用" : "已关闭") +
        (KBEngine.__USE_GATEWAY ? (" env=" + cfg.environment) : ""));
};

/** 由业务层注入的 Socket 工厂：function(addr, component) -> WebSocket 兼容对象 */
KBEngine.__gatewaySocketFactory = null;

/**
 * 创建底层连接。网关模式下交给工厂，否则走原生 WebSocket。
 * @param {string} addr 形如 ws://host:port
 */
KBEngine.__createSocket = function (addr)
{
    if (!KBEngine.__USE_GATEWAY || KBEngine.__gatewaySocketFactory == null)
    {
        return new WebSocket(addr);
    }

    // 组件编号：Loginapp = 1，Baseapp = 2
    var component = (KBEngine.app.currconnect === "baseapp") ? 2 : 1;
    KBEngine.INFO_MSG("[网关] 建立安全连接 addr=" + addr + " component=" + component);
    return KBEngine.__gatewaySocketFactory(addr, component);
};

/**
 * Baseapp 端口映射：服务端返回 KBE 原始端口（如 20016），
 * 网关模式下需 +10000 得到网关入口（30016）。
 * 已在 30000 段的值不再叠加，避免重复映射。
 */
KBEngine.__mapGatewayPort = function (port)
{
    if (!KBEngine.__USE_GATEWAY) return port;
    if (!port) return port;
    if (port < 20000 || port >= 30000) return port;
    var mapped = port + 10000;
    KBEngine.INFO_MSG("[网关] Baseapp 端口映射 " + port + " -> " + mapped);
    return mapped;
};
