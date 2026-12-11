"""Pilnais treniņš — trīs eksperimenti, gala modelis un treniņa līknes."""
import json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
from mans_projekts_signs import *

EXPERIMENTS=[
("E1","Bāzes CNN",{"batch_norm":False,"dropout":0.0,"batch_size":128}),
("E2","+ BatchNorm",{"batch_norm":True,"dropout":0.0,"batch_size":128}),
("E3","+ Dropout",{"batch_norm":True,"dropout":0.35,"batch_size":128}),]


def save_curves(history):
    REPORT_DIR.mkdir(parents=True,exist_ok=True)
    epochs=[x["epoch"] for x in history]
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    axes[0].plot(epochs,[x["train_loss"] for x in history],label="treniņš")
    axes[0].plot(epochs,[x["val_loss"] for x in history],label="validācija"); axes[0].set_title("Loss")
    axes[1].plot(epochs,[x["train_acc"] for x in history],label="treniņš")
    axes[1].plot(epochs,[x["val_acc"] for x in history],label="validācija"); axes[1].set_title("Accuracy")
    for ax in axes: ax.set_xlabel("epoha"); ax.grid(alpha=.25); ax.legend()
    fig.tight_layout(); fig.savefig(REPORT_DIR/"training_curves.png",dpi=140,bbox_inches="tight"); plt.close(fig)


def main():
    device=get_device(); all_train,_=get_gtsrb_data(); train_df,val_df=split_train_val(all_train,seed=SEED)
    print(f"Ierīce: {device}; treniņš: {len(train_df)}, validācija: {len(val_df)}")
    x_train=load_images(train_df,32,False); x_val=load_images(val_df,32,False)
    y_train=train_df["ClassId"].to_numpy(); y_val=val_df["ClassId"].to_numpy()
    mean,std=channel_stats(x_train); mean,std=mean.to(device),std.to(device)
    results=[]; best_config=None; best_acc=-1
    for eid,title,config in EXPERIMENTS:
        print(f"{eid}: {title}"); model,history=train_model(config,x_train,y_train,x_val,y_val,mean,std,5,device)
        acc=max(x["val_acc"] for x in history); print(f"Labākā validācijas accuracy: {acc:.2%}")
        results.append({"id":eid,"title":title,"val_acc":acc,"config":config,"history":history})
        if acc>best_acc: best_acc=acc; best_config=config
    print("Trenē gala modeli ...")
    def on_epoch(row,_): print(f"{row['epoch']:02d}: val acc {row['val_acc']:.2%}, val loss {row['val_loss']:.4f}")
    model,final_history=train_model(best_config,x_train,y_train,x_val,y_val,mean,std,18,device,on_epoch=on_epoch)
    best_epoch=max(final_history,key=lambda x:x["val_acc"])
    torch.save({"state_dict":model.state_dict(),"config":best_config,"mean":mean.cpu(),"std":std.cpu(),"best_epoch":best_epoch["epoch"]},WEIGHTS_PATH)
    save_curves(final_history)
    HISTORY_PATH.write_text(json.dumps({"seed":SEED,"device":str(device),"experiments":results,"final":{"config":best_config,"history":final_history,"best_epoch":best_epoch["epoch"]}},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Saglabāts: {WEIGHTS_PATH}")

if __name__=="__main__": main()
