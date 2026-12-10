"""Tiešraides 8 epohu treniņa demonstrācija; testa kopa netiek lietota."""
import queue,sys,threading,tkinter as tk
from pathlib import Path
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
EPOCHS=8
from mans_projekts_signs import CLASS_NAMES,SEED,get_device,get_gtsrb_data,load_images,channel_stats,predict,split_train_val,train_model


def worker(events,stop):
    try:
        import numpy as np
        device=get_device(); all_train,_=get_gtsrb_data(); train_df,val_df=split_train_val(all_train,seed=SEED)
        train_df=train_df.iloc[::8].reset_index(drop=True); val_df=val_df.iloc[::8].reset_index(drop=True)
        x_train=load_images(train_df,32,True); x_val=load_images(val_df,32,True)
        y_train=train_df["ClassId"].to_numpy(); y_val=val_df["ClassId"].to_numpy()
        mean,std=channel_stats(x_train); mean,std=mean.to(device),std.to(device)
        rng=np.random.default_rng(SEED); shown=np.sort(rng.choice(len(val_df),size=9,replace=False))
        thumbs=[load_images(val_df.iloc[[i]],96,True)[0] for i in shown]
        events.put(("ready",thumbs,[CLASS_NAMES[int(y_val[i])] for i in shown],str(device)))
        def on_epoch(row,model):
            probs=predict(model,x_val[shown],mean,std,device); guesses=[]
            for p,true in zip(probs,y_val[shown]):
                guess=int(p.argmax()); guesses.append((CLASS_NAMES[guess],float(p[guess]),guess==int(true)))
            events.put(("epoch",row,guesses))
        train_model(
            {"batch_norm":True,"dropout":.25,"batch_size":64},
            x_train,y_train,x_val,y_val,mean,std,EPOCHS,device,
            on_epoch=on_epoch,should_stop=stop.is_set,
        )
        events.put(("done",))
    except Exception as error: events.put(("error",f"{type(error).__name__}: {error}"))


class LiveApp:
    def __init__(self,root):
        self.root=root; self.events=queue.Queue(); self.stop=threading.Event(); self.images=[]; self.truth=[]; self.guesses=[]
        root.title("GTSRB — tiešraides treniņš"); root.geometry("950x680")
        tk.Label(root,text="Ceļa zīmju atpazīšana",font=("Segoe UI",18,"bold")).pack(pady=8)
        self.status=tk.StringVar(value="Ielādē datus..."); tk.Label(root,textvariable=self.status).pack()
        self.canvas=tk.Canvas(root,bg="#f6f6f6",height=500); self.canvas.pack(fill="both",expand=True,padx=12,pady=10)
        threading.Thread(target=worker,args=(self.events,self.stop),daemon=True).start(); root.after(100,self.poll); root.protocol("WM_DELETE_WINDOW",self.close)
    def poll(self):
        try:
            while True:
                m=self.events.get_nowait()
                if m[0]=="ready":
                    from PIL import Image,ImageTk
                    self.images=[ImageTk.PhotoImage(Image.fromarray(x)) for x in m[1]]; self.truth=m[2]; self.status.set("Ierīce: "+m[3]); self.draw()
                elif m[0]=="epoch":
                    row,guesses=m[1],m[2]; self.guesses=guesses
                    self.status.set(f"Epoha {row['epoch']}/{EPOCHS} · loss {row['train_loss']:.3f}/{row['val_loss']:.3f} · accuracy {row['train_acc']:.1%}/{row['val_acc']:.1%}"); self.draw()
                elif m[0]=="done": self.status.set("Parauga treniņš pabeigts; testa kopa netika izmantota.")
                elif m[0]=="error": self.status.set("Kļūda: "+m[1])
        except queue.Empty: pass
        self.root.after(100,self.poll)
    def draw(self):
        self.canvas.delete("all"); w=max(self.canvas.winfo_width(),760); h=max(self.canvas.winfo_height(),400)
        if not self.images: self.canvas.create_text(w/2,h/2,text="Ielādē 9 validācijas zīmes..."); return
        cw,ch=w/3,h/3
        for i,image in enumerate(self.images):
            x,y=(i%3+.5)*cw,(i//3+.5)*ch; self.canvas.create_image(x,y-20,image=image)
            color,caption="#777","gaida minējumu"
            if self.guesses:
                name,confidence,correct=self.guesses[i]; color="#198754" if correct else "#c62828"; caption=f"{name}: {confidence:.0%}"
            self.canvas.create_rectangle(x-48,y-68,x+48,y+28,outline=color,width=3)
            self.canvas.create_text(x,y+42,text=caption,width=cw-10); self.canvas.create_text(x,y+60,text="īstā: "+self.truth[i],width=cw-10)
    def close(self): self.stop.set(); self.root.destroy()


def main(): root=tk.Tk(); LiveApp(root); root.mainloop()
if __name__=="__main__": main()
