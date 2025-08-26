from __future__ import annotations
from tkinter import Tk,Button,Text,Entry,Frame,messagebox,Label,Listbox,filedialog
from tkinter.ttk import Progressbar
from jawa.cf import ClassFile
from jawa.fields import Field as JField
from jawa.methods import Method as JMethod
from zipfile import ZipFile,ZipInfo
from os import makedirs
from os.path import isfile,basename
from traceback import print_exc
import json
import io

FONT_SIZE = 10
FONT_STYLE = "Cascadia Mono"

FORE_CLASSNAME  = "magenta"
FORE_BASICTYPE  = "#1c74d6"
FORE_CONSTANTS  = "#569cd6"
FORE_VARIABLES  = "#9cdcee"
FORE_CLASSTYPE  = "#4ec9b0"
FORE_PLAINTEXT  = "#cccccc"
FORE_FUNCTIONS  = "#dcdcaa"
FORE_JKEYWORDS  = "#b986c0"

JNI_BASE_TYPE = 'VZCBSIJFD'

JAVA_BASE_TYPE = [
    'boolean',
    'byte',
    'char',
    'short',
    'int',
    'long',
    'float',
    'double',
    'void'
]

class MappingsField:
    def __init__(self):
        self.field_name = ""
        self.field_type = ""
        self.raw_name = ""
    def __str__(self):
        return f"{self.field_type} {self.field_name} -> {self.raw_name}"
    def __repr__(self):
        return f"<MappingsField: {repr(str(self))}>"

class MappingsMethod:
    def __init__(self):
        self.method_name = ""
        self.method_return = ""
        self.method_params:list[str] = {}
        self.raw_name = ""
        self.start_line = 0
        self.end_line = 0
    def __str__(self):
        return f"{'%d:%d:'%(self.start_line,self.end_line) if self.start_line else ''}{self.method_return} {self.method_name}({','.join(self.method_params)}) -> {self.raw_name}"
    def __repr__(self):
        return f"<MappingsMethod: {repr(str(self))}>"

class MappingsClass:
    def __init__(self):
        self.class_name = ""
        self.content:list[MappingsField|MappingsMethod] = []
        self.raw_name = ""
    def __str__(self):
        return f'{self.class_name} -> {self.raw_name}\n{'\n'.join(["    "+str(i) for i in self.content])}'
    def __repr__(self):
        return f'<MappingsClass: "{self.class_name} -> {self.raw_name}"'

class MappingsFile:
    def __init__(self):
        self.cls_list:list[MappingsClass] = []
    def __str__(self):
        return '\n'.join([str(i) for i in self.cls_list])

def parse_mappings(lines:list[str],prog_updater:ProgressUpdater=None):
    file = MappingsFile()
    if prog_updater:
        prog_updater.set_range(0,len(lines)-1)
    for index,_line in enumerate(lines):
        if prog_updater:
            prog_updater.set_value(index)
        line = _line.strip()
        if line:
            if line.startswith('#'):
                continue
            if line.endswith(':'):  # class
                line = line[:-1]
                if '->' in line:
                    cls_name,raw_name = [i.strip() for i in line.split('->')]
                    cls_obj = MappingsClass()
                    cls_obj.class_name = cls_name
                    cls_obj.raw_name = raw_name
                    file.cls_list.append(cls_obj)
                else:
                    print("Warning: Unknown line:",repr(line))
            else:
                if '(' in line and ')' in line:
                    if ':' in line:
                        start_ln,end_ln,funcdef = line.split(':')
                    else:
                        start_ln,end_ln,funcdef = '0','0',line
                    method_obj = MappingsMethod()
                    method_obj.start_line = int(start_ln)
                    method_obj.end_line = int(end_ln)
                    # return_type method_name(param_type,...) -> raw_name
                    return_type,method_def,_,raw_name = funcdef.split(' ')
                    method_name,method_params_def = method_def[:-1].split('(')
                    method_obj.method_name = method_name
                    method_obj.method_return = return_type
                    method_obj.method_params = method_params_def.split(',')
                    method_obj.raw_name = raw_name
                    file.cls_list[-1].content.append(method_obj)
                else:
                    # field_type field_name -> raw_name
                    field_type,field_name,_,raw_name = line.split(' ')
                    field_obj = MappingsField()
                    field_obj.field_name = field_name
                    field_obj.field_type = field_type
                    field_obj.raw_name = raw_name
                    file.cls_list[-1].content.append(field_obj)
    return file
                            
class JarFile:
    def __init__(self,file:str|io.BytesIO,progress_updater:ProgressUpdater|None=None):
        self.file = file
        self.filelist:dict[str,ClassFile] = {}
        self.progress_updater = progress_updater
        with ZipFile(file) as zfo:
            length = len(zfo.filelist)
            if self.progress_updater:
                self.progress_updater.set_range(0,length-1)
            for index,info in enumerate(zfo.filelist):
                if info.filename.lower().endswith('.class'):
                    buf = io.BytesIO()
                    d = zfo.read(info)
                    buf.write(d)
                    buf.seek(0)
                    self.filelist[info.filename] = ClassFile(buf)
                    buf.close()
                    if self.progress_updater:
                        self.progress_updater.set_value(index)
                else:
                    if self.progress_updater:
                        self.progress_updater.set_value(index)
    def __contains__(self,item):
        if isinstance(item,str):
            return item in self.filelist
        return False
        
    def __getitem__(self,item):
        if isinstance(item,str):
            return self.filelist[item]
        raise KeyError(item)
    
    def get_from_id(self,jid:str):
        path = jid.replace('.','/')+'.class'
        return self[path]

class TinySRGFile:
    def __init__(self,filepath:str,progupdater:ProgressUpdater):
        self.clslst:list[dict[str,str|list[dict[str,str]]]] = []
        self.progupdater = progupdater
        with open(filepath,'r',encoding='utf-8') as fo:
            lines = fo.read().split('\n')
            self.parse(lines)

    def parse(self,lines:list[str]):
        l = len(lines)
        clsptr = None
        self.progupdater.set_range(0,l-1)
        for index,line in enumerate(lines):
            #print('index=',index)
            #print('line=',repr(line))
            if line.strip():
                if line.startswith('\t\t') or line.startswith('tsrg2 '): # param/filehead
                    pass # 无需处理
                elif line[0] == '\t':   # method/field
                    line = line[1:]
                    if '(' in line : # method
                        raw_name,_,srg_name,_ = line.split(' ') # 不要descriptor，JarFile能获取到
                        clsptr.append({
                            "type":"method",
                            "raw":raw_name,
                            "srg":srg_name
                        })
                    else:
                        raw_name,srg_name,_ = line.split(' ')
                        clsptr.append({
                            "type":"field",
                            "raw":raw_name,
                            "srg":srg_name
                        })
                else:
                    raw_name,srg_name,_ = line.split(' ')
                    clsptr = []
                    self.clslst.append({
                        "raw":raw_name,
                        "srg":srg_name,
                        "content":clsptr
                    })
            self.progupdater.set_value(index)

    def findclass(self,obfclass:str):
        for clazz in self.clslst:
            if clazz['raw'] == obfclass:
                return clazz
    
    def findfield(self,obfclass:dict[str, str | list[dict[str, str]]],obffield:str):
        for item in obfclass['content']:
            item:dict[str,str]
            if item['type'] == 'field' and item['raw'] == obffield:
                return item['srg']
    
    def findmethod(self,obfclass:dict[str, str | list[dict[str, str]]],obfmethod:str):
        for item in obfclass['content']:
            item:list[str,str]
            if item['type'] == 'method' and item['raw'] == obfmethod:
                return item['srg']

def parse_jtype(sig:str):
    if len(sig) == 1 and sig in JNI_BASE_TYPE:
        return sig
    elif sig.startswith('L') and sig.endswith(';'):
        return sig[1:-1]
    else:
        return ''

def parse_descriptor(sig:str) -> dict[str,str|list[str]]:
    if '(' in sig:
        # Method
        # (paramType,...) returnType
        index = sig.index(')')
        params:list[str] = [parse_jtype(p) for p in sig[1:index].split(',')]
        ret = parse_jtype(sig[index+1:])
        return {
            "type":"method",
            "rettype":ret,
            "params":params
        }
    else:
        # Field
        # returnType
        return {
            "type":"field",
            "vartype":parse_jtype(sig)
        }

def get_type_forge_descriptor(typename:str,file:MappingsFile):
    if typename and typename in JNI_BASE_TYPE:
        return typename
    for cls in file.cls_list:
        if cls.raw_name == typename:
            return cls.class_name.replace('.','/')
    return typename

def get_forge_sig(item:JMethod|JField,file:MappingsFile):
    if isinstance(item,JMethod):
        info = parse_descriptor(item.descriptor.value)
        pts = []
        for p in info['params']:
            pt = get_type_forge_descriptor(p,file)
            if pt and pt not in JNI_BASE_TYPE:
                pt = f"L{pt};"
            pts.append(pt)
        ps = ','.join(pts)
        rt = get_type_forge_descriptor(info['rettype'],file)
        if rt not in JNI_BASE_TYPE:
            rt = f'L{rt};'
        return f'({ps}){rt}'
    else:
        info = parse_descriptor(item.descriptor.value)
        vt = get_type_forge_descriptor(info['vartype'],file)
        if vt not in JNI_BASE_TYPE:
            vt = f'L{vt};'
        return vt

#region UI

class ProgressUpdater:
    def __init__(self,progress_bar:Progressbar):
        self.progress_bar = progress_bar
    def set_range(self,p_min:int,p_max:int):
        self.progress_bar.config(value=p_min,maximum=p_max)
        self.progress_bar.update()
    def set_value(self,value:int):
        self.progress_bar['value'] = value
        self.progress_bar.update()

class BaseFrame(Frame):
    def __init__(self,master:MainWindow):
        super().__init__(master)
        self.master:MainWindow
        self.create_widgets()
        self.showing = True
        self.hide_frame()
    def create_widgets(self):
        pass
    def show_frame(self):
        if self.showing:
            return
        self.showing = True
        self.pack(fill='both')
        self.on_show()
    def hide_frame(self):
        if not self.showing:
            return
        self.showing = False
        self.forget()
        self.on_hide()
    def on_show(self):
        pass
    def on_hide(self):
        pass

class Frame_SelectFile(BaseFrame):
    def create_widgets(self):
        self.btn_open_jar_file = Button(self,text="Open JAR File",command=self.open_jar_file,width=16)
        self.btn_open_jar_file.grid(column=0,row=0)
        self.btn_open_map_file = Button(self,text="Open MAP File",command=self.open_map_file,width=16)
        self.btn_open_map_file.grid(column=0,row=1)
        self.btn_open_srg_file = Button(self,text="Open SRG File",command=self.open_srg_file,width=16)
        self.btn_open_srg_file.grid(column=0,row=2)
        self.btn_continue = Button(self,text="Continue",command=self.ctn,width=16)
        self.btn_continue.grid(column=0,row=3)
        self.pbar = Progressbar(self,length=240)
        self.pbar.grid(column=0,row=4)
        self.pupdater = ProgressUpdater(self.pbar)
        self.srg_file = None

    def on_show(self):
        self.btn_open_jar_file.config(state='normal')
        self.btn_open_map_file.config(state='disabled')
        self.btn_open_srg_file.config(state='disabled')
        self.btn_continue.config(state='disabled')

    def on_hide(self):
        ...

    def open_jar_file(self):
        self.btn_open_jar_file.config(state='disabled')
        self.btn_open_map_file.config(state='disabled')
        self.btn_open_srg_file.config(state='disabled')
        self.btn_continue.config(state='disabled')
        path = filedialog.askopenfilename(title='Open JAR File',filetypes=[("Client JAR File",'*.jar'),("All Files","*")])
        if not path:
            self.btn_open_jar_file.config(state='normal')
            return
        with open(path,'rb') as file:
            if path.lower().endswith('.jar'):
                try:
                    self.master.jar_file_obj = JarFile(file,self.pupdater)
                except RuntimeError:
                    print_exc()
                    messagebox.showerror('Error',"Invalid JAR File")
                    self.btn_open_jar_file.config(state='normal')
                except:
                    print_exc()
                    messagebox.showerror("Error","Unknown Exception")
                    self.btn_open_jar_file.config(state='normal')
                else:
                    self.btn_open_jar_file.config(state='disabled')
                    self.btn_open_map_file.config(state='normal')
                finally:
                    file.close()
            else:
                print_exc()
                messagebox.showerror('Error',"Invalid JAR File")
        
    def open_map_file(self):
        self.btn_open_jar_file.config(state='disabled')
        self.btn_open_map_file.config(state='disabled')
        self.btn_open_srg_file.config(state='disabled')
        self.btn_continue.config(state='disabled')
        filepath = filedialog.askopenfilename(title="Open MAP File",filetypes=[("Client Mappings File","*.txt"),("All Files","*")])
        if not filepath:
            self.btn_open_map_file.config(state='normal')
            return
        with open(filepath,'r',encoding='utf-8') as file:
            lines = file.read().split('\n')
            try:
                self.master.map_file_obj = parse_mappings(lines,self.pupdater)
            except:
                print_exc()
                messagebox.showerror('Error',"Parse mappings file failed")
                self.btn_open_map_file.config(state='normal')
            else:
                self.btn_continue.config(state='normal')
                self.btn_open_srg_file.config(state='normal')

    def open_srg_file(self):
        self.btn_open_jar_file.config(state='disabled')
        self.btn_open_map_file.config(state='disabled')
        self.btn_open_srg_file.config(state='disabled')
        self.btn_continue.config(state='disabled')
        filepath = filedialog.askopenfilename(title="Open SRG File",filetypes=[("Forge TinySRG Mappings File","*.tsrg"),("All Files","*")])
        if not filepath:
            self.btn_open_srg_file.config(state='normal')
            self.btn_continue.config(state='normal')
            return
        try:
            self.srg_file = TinySRGFile(filepath,self.pupdater)
        except:
            print_exc()
            messagebox.showerror("Error","Parse SRG file failed")
            self.btn_open_srg_file.config(state='normal')
            self.btn_continue.config(state='normal')
        else:
            self.master.srg_file_obj = self.srg_file
            self.master.goto_frame_classlist()

    def ctn(self):
        self.master.srg_file_obj = None
        self.master.goto_frame_classlist()

class Frame_ClassList(BaseFrame):
    def create_widgets(self):
        self.indexes_lsbox:dict[str,tuple[MappingsClass,MappingsField|MappingsMethod]] = {}
        self.indexes_search_result:list[int] = []
        self.index_result = 0
        self.lsbox_classlist = Listbox(self,height=20,width=160,font=(FONT_STYLE,FONT_SIZE),bg='#000000',fg='#ffffff')
        self.lsbox_classlist.bind('<<ListboxSelect>>',self.on_select)
        self.lsbox_classlist.pack(fill='x')
        self.btn_search = Button(self,text="Search",background='#393939',foreground='#ffffff',activebackground="#6666ff",activeforeground='#ffffff',command=self.search)
        self.btn_search.pack(fill='x')
        self.entry_search = Entry(self,background='#555555',foreground='#ffffff')
        self.entry_search.pack(fill='x')
        self.label_search_result = Label(self,text="Search Result: 0/0",background='#393939',foreground='#ffffff')
        self.label_search_result.pack(fill='x')
        self.btn_search_result_up = Button(self,text="Last",background='#393939',foreground='#ffffff',activebackground='#6666ff',activeforeground='#ffffff',command=self.search_result_up)
        self.btn_search_result_up.pack(fill='x')
        self.btn_search_result_down = Button(self,text="Next",background='#393939',foreground='#ffffff',activebackground='#6666ff',activeforeground='#ffffff',command=self.search_result_down)
        self.btn_search_result_down.pack(fill='x')
        self.text_selected = Text(self,height=14,font=(FONT_STYLE,FONT_SIZE),background='#000000')
        self.text_selected.tag_configure('plaintext',foreground=FORE_PLAINTEXT)
        self.text_selected.tag_configure('classname',foreground=FORE_CLASSNAME)
        self.text_selected.tag_configure('classtype',foreground=FORE_CLASSTYPE)
        self.text_selected.tag_configure('basictype',foreground=FORE_BASICTYPE)
        self.text_selected.tag_configure('variables',foreground=FORE_VARIABLES)
        self.text_selected.tag_configure('functions',foreground=FORE_FUNCTIONS)
        self.text_selected.tag_configure('jkeywords',foreground=FORE_JKEYWORDS)
        self.text_selected.pack(fill='x')

    def set_item(self,objcls:MappingsClass,obj:MappingsField|MappingsMethod):     
        self.text_selected.delete('1.0','end')
        if isinstance(obj,MappingsMethod):
            if isinstance(self.master.jar_file_obj,JarFile):
                try:
                    cf = self.master.jar_file_obj.get_from_id(objcls.raw_name)
                except KeyError:
                    print("Error: Class not found:",repr(objcls),',',repr(obj))
                    return
                for method in cf.methods:
                    method:JMethod
                    if method.name.value == obj.raw_name:
                        break
                else:
                    print("Error: Method not found")
                    return
                flags = []
                if method.access_flags.get('acc_public'):
                    flags.append('public')
                if method.access_flags.get('acc_private'):
                    flags.append('private')
                if method.access_flags.get('acc_protected'):
                    flags.append('protected')
                if method.access_flags.get('acc_static'):
                    flags.append('static')
                if method.access_flags.get('acc_final'):
                    flags.append('final')
                if method.access_flags.get('acc_native'):
                    flags.append('native')
                if method.access_flags.get('acc_abstract'):
                    flags.append('abstract')
                if method.access_flags.get('acc_strict'):
                    flags.append('strictfp')
                is_synthetic = method.access_flags.get('acc_synthetic') # 嵌套
                is_varargs = method.access_flags.get('acc_varargs')     # 长参
                is_bridge = method.access_flags.get('acc_bridge')       # 泛型
                self.text_selected.insert('end','ClassPath: ','plaintext')
                self.text_selected.insert('end',objcls.class_name,'classname')
                self.text_selected.insert('end',f'\nFilePath: {objcls.raw_name.replace('.','/')}.class\nItemType: Method\nJNIPath: {objcls.raw_name.replace('.','/')}\n','plaintext')
                self.text_selected.insert('end',f'IsSynthetic: {is_synthetic}\nIsVarArgs: {is_varargs}\nIsBridge: {is_bridge}\n','plaintext')
                if self.master.srg_file_obj:
                    srg_cls = self.master.srg_file_obj.findclass(objcls.raw_name)
                    if srg_cls:
                        srg_method = self.master.srg_file_obj.findmethod(srg_cls,obj.raw_name)
                        if srg_method:
                            self.text_selected.insert('end',f'SRGClassName: {srg_cls['srg']}\nSRGFieldName: {srg_method}\nForgeDescriptor: {get_forge_sig(method,self.master.map_file_obj)}\n','plaintext')
                self.text_selected.insert('end',f'Descriptor: {method.descriptor.value}\nMethodName: {obj.raw_name}\n','plaintext')
                clsflags = []
                if cf.access_flags.get('acc_annotation'):
                    self.text_selected.insert('end','@interface\n','functions')
                if cf.access_flags.get('acc_public'):
                    clsflags.append('public')
                if cf.access_flags.get('acc_final'):
                    clsflags.append('final')
                if cf.access_flags.get('acc_abstract'):
                    clsflags.append('abstract')
                if cf.access_flags.get('acc_interface'):
                    clsflags.append('interface')
                elif cf.access_flags.get('acc_enum'):
                    clsflags.append('enum')
                else:
                    clsflags.append('class')
                self.text_selected.insert('end',' '.join(clsflags)+' ','jkeywords')
                self.text_selected.insert('end',objcls.class_name+'\n','classtype')
                for flag in flags:
                    self.text_selected.insert('end',flag+' ','jkeywords')
                self.text_selected.insert('end',obj.method_return+' ','basictype' if obj.method_return in JAVA_BASE_TYPE else 'classtype')
                self.text_selected.insert('end',obj.method_name,'functions')
                self.text_selected.insert('end','(','plaintext')
                for i,pt in enumerate(obj.method_params):
                    is_end = (i==len(obj.method_params)-1)
                    if is_varargs and i == is_end:
                        self.text_selected.insert('end',pt.replace('[]','...'),'basictype' if pt in JAVA_BASE_TYPE else 'classtype')
                    else:
                        self.text_selected.insert('end',pt,'basictype' if pt in JAVA_BASE_TYPE else 'classtype')
                    if is_end:
                        self.text_selected.insert('end',')','plaintext')
                    else:
                        self.text_selected.insert('end',', ','plaintext')
        else:
            if isinstance(self.master.jar_file_obj,JarFile):
                try:
                    cf = self.master.jar_file_obj.get_from_id(objcls.raw_name)
                except KeyError:
                    print("Error: Class not found",repr(objcls),',',repr(obj))
                    print_exc()
                    return
                for field in cf.fields:
                    field:JField
                    if field.name.value == obj.raw_name:
                        break
                else:
                    print("Error: Field not found")
                    print_exc()
                    return
                flags = []
                is_final = False
                if field.access_flags.get('acc_public'):flags.append('public')
                if field.access_flags.get('acc_private'):flags.append('private')
                if field.access_flags.get('acc_protected'):flags.append('protected')
                if field.access_flags.get('acc_static'):flags.append('static')
                if field.access_flags.get('acc_final'):flags.append('final');is_final = True
                if field.access_flags.get('acc_volatile'):flags.append('volatile')
                if field.access_flags.get('acc_transient'):flags.append('transient')
                is_synthetic = field.access_flags.get('acc_synthetic')  # 嵌套
                is_enumconst = field.access_flags.get('acc_enum')       # Enum常量
                self.text_selected.insert('end','ClassPath: ','plaintext')
                self.text_selected.insert('end',objcls.class_name,'classname')
                self.text_selected.insert('end',f'\nFilePath: {objcls.raw_name.replace('.','/')}.class\nItemType: Field\nJNIPath: {objcls.raw_name.replace('.','/')}\n','plaintext')
                self.text_selected.insert('end',f'IsSynthetic: {is_synthetic}\nEnumConst: {is_enumconst}\n','plaintext')
                if self.master.srg_file_obj:
                    srg_cls = self.master.srg_file_obj.findclass(objcls.raw_name)
                    if srg_cls:
                        srg_field = self.master.srg_file_obj.findfield(srg_cls,obj.raw_name)
                        if srg_field:
                            self.text_selected.insert('end',f'SRGClassName: {srg_cls['srg']}\nSRGMethodName: {srg_field}\nForgeDescriptor: {get_forge_sig(field,self.master.map_file_obj)}\n','plaintext')
                self.text_selected.insert('end',f'Descriptor: {field.descriptor.value}\nMethodName: {obj.raw_name}\n','plaintext')
                clsflags = []
                if cf.access_flags.get('acc_annotation'):
                    self.text_selected.insert('end','@interface\n','functions')
                if cf.access_flags.get('acc_public'):
                    clsflags.append('public')
                if cf.access_flags.get('acc_final'):
                    clsflags.append('final')
                if cf.access_flags.get('acc_abstract'):
                    clsflags.append('abstract')
                if cf.access_flags.get('acc_interface'):
                    clsflags.append('interface')
                elif cf.access_flags.get('acc_enum'):
                    clsflags.append('enum')
                else:
                    clsflags.append('class')
                self.text_selected.insert('end',' '.join(clsflags)+' ','jkeywords')
                self.text_selected.insert('end',objcls.class_name+'\n','classtype')
                for flag in flags:
                    self.text_selected.insert('end',flag+' ','jkeywords')
                self.text_selected.insert('end',obj.field_type+' ','basictype' if obj.field_type in JAVA_BASE_TYPE else 'classtype')
                self.text_selected.insert('end',obj.field_name,'basictype' if is_enumconst else ('constants' if is_final else 'variables'))

    def on_select(self,e):
        selected_index = self.lsbox_classlist.curselection()
        if not selected_index:
            return
        index = self.lsbox_classlist.get(selected_index)
        cls,item = self.indexes_lsbox[index]
        #print("Selected:",repr(cls),repr(item))
        self.set_item(cls,item)

    def init_frame(self):
        if not hasattr(self.master,'jar_file_obj') or not hasattr(self.master,'map_file_obj'):
            print("Error: \"jar_file_obj\" or \"map_file_obj\" not found")
            messagebox.showerror("Error","Cannot open file")
            return
        if not isinstance(self.master.jar_file_obj,JarFile) or not isinstance(self.master.map_file_obj,MappingsFile):
            print("Error: \"jar_file_obj\" or \"map_file_obj\" is invalid")
            messagebox.showerror("Error","Cannot open file")
            return
        for mcls in self.master.map_file_obj.cls_list:
            for item in mcls.content:
                if isinstance(item,MappingsField):
                    name = f'[({mcls.raw_name}){mcls.class_name}] {item.field_type} {item.field_name} -> {item.raw_name}'
                else:
                    name = f'[({mcls.raw_name}){mcls.class_name}] {item.method_return} {item.method_name}({", ".join(item.method_params)}) -> {item.raw_name}'
                self.indexes_lsbox[name] = (mcls,item)
                self.lsbox_classlist.insert('end',name)

    def on_show(self):
        #self.lsbox_classlist.insert('end','[com.minecraft.client.Minecraft] com.minecraft.client.Minecraft getInstance()')
        ...
    
    def search(self):
        self.indexes_search_result = []
        self.index_result = 0
        self.label_search_result.config(text="Searching...")
        self.label_search_result.update()
        text = self.entry_search.get().strip()
        if not text.replace(' ',''):
            messagebox.showerror("Error","String is empty")
            return
        if ' ' in text:
            texts = text.split(' ')
            for i,k in enumerate(self.indexes_lsbox.keys()):
                for t in texts:
                    if t not in k:
                        break
                else:
                    self.indexes_search_result.append(i)
        else:
            for i,k in enumerate(self.indexes_lsbox.keys()):
                if text in k:
                    self.indexes_search_result.append(i)
        self.label_search_result.config(text=f"Search Result: 0/{len(self.indexes_search_result)}")
        messagebox.showinfo("Info",f"Search was done.\n{len(self.indexes_search_result)} results")

    def search_result_up(self):
        if not self.indexes_search_result:
            return
        maxindex = len(self.indexes_search_result)-1
        if self.index_result == 0:
            self.index_result = maxindex
        else:
            self.index_result -= 1
        self.label_search_result.config(text=f"Search Result: {self.index_result+1}/{maxindex+1}")
        self.master.update_idletasks()
        self.lsbox_classlist.see(self.indexes_search_result[self.index_result])
        self.lsbox_classlist.selection_clear(0,'end')
        self.lsbox_classlist.selection_set(self.indexes_search_result[self.index_result])

    def search_result_down(self):
        if not self.indexes_search_result:
            return
        maxindex = len(self.indexes_search_result)-1
        if self.index_result == maxindex:
            self.index_result = 0
        else:
            self.index_result += 1
        self.label_search_result.config(text=f"Search Result: {self.index_result+1}/{maxindex+1}")
        self.master.update_idletasks()
        self.lsbox_classlist.see(self.indexes_search_result[self.index_result])
        self.lsbox_classlist.selection_clear(0,'end')
        self.lsbox_classlist.selection_set(self.indexes_search_result[self.index_result])

class MainWindow(Tk):
    def __init__(self):
        super().__init__()
        self.title("Visualization Minecraft Mappings")
        self.resizable(False,False)
        self.jar_file_obj:None|JarFile
        self.map_file_obj:None|MappingsFile
        self.srg_file_obj:None|TinySRGFile
        self.page_selectfile = Frame_SelectFile(self)
        self.page_selectfile.show_frame()
        self.page_classlist = Frame_ClassList(self)
        #self.page_classlist.show_frame()
    
    def goto_frame_classlist(self):
        self.page_selectfile.hide_frame()
        self.page_classlist.init_frame()
        self.page_classlist.show_frame()



#endregion

if __name__ == "__main__":
    MainWindow().mainloop()