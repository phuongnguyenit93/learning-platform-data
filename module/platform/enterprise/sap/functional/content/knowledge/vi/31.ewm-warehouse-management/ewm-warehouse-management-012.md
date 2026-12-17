# Đối chiếu tồn theo bin, handling unit, batch và stock type với storage location rồi xử lý lệch trạng thái

## 1. Bối cảnh và mục tiêu học tập

Trong **SAP Extended Warehouse Management (EWM)**, một số lượng hàng tồn không chỉ được mô tả bằng **material** và **storage location**: người quản lý kho còn cần biết hàng đang ở **storage bin nào**, được chứa trong **handling unit (HU) nào**, thuộc **batch/lô nào**, có **stock type/trạng thái nào**, có **warehouse task (WT)** đang mở hoặc đã xác nhận, và đã có **goods receipt/goods issue** đồng bộ với quản lý tồn kho của ERP hay chưa. Vì thế, hai màn hình có thể hiển thị các số lượng khác nhau mà chưa chắc đã có thất thoát thực tế; đôi khi chúng khác **cấp tổng hợp, thời điểm snapshot, trạng thái hoặc phạm vi chọn**.

Bài này thuộc chương **Quản lý kho SAP EWM**, trong phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng các quy trình mua, bán, sản xuất, logistics, tài chính và kiểm soát chi phí; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa phân hệ để tìm sai lệch. Đề bài là **“Đối chiếu tồn theo bin, handling unit, batch và stock type với storage location rồi xử lý lệch trạng thái”**. Mục tiêu không phải chỉ làm cho hai grand total giống nhau mà còn bảo đảm **đúng vị trí vật lý, đúng HU, đúng lô, đúng quyền sử dụng và đúng dấu vết hàng nhập/xuất**.

Sau bài học, người học có thể:

1. Phân biệt **EWM warehouse/stock bin/HU/batch/stock type** với **ERP Inventory Management (IM) plant/storage location/stock category** và hàng **available for picking**.
2. Chọn cùng một **mốc thời gian, đơn vị tính, material, batch, owner/entitled party, plant, storage location và trạng thái** để đối chiếu.
3. Đối chiếu tồn **HH-08 lô L8 tại TM01/K01** sau hai lần nhập, hai lần xuất và một lần khách trả hàng trong tình huống thực hành **thuong-mai**.
4. Xử lý chính xác các nhánh thử độc lập: **HU-82 tách 35 hàng đạt/5 chờ kiểm**, **WT chỉ lấy 23/25**, **đã pick 25 nhưng giảm nhu cầu xuất xuống 20**, và **máy quét hoặc phiếu trả gửi lặp**.
5. Tìm nguyên nhân lệch số do **WT đang mở, hàng ở staging/interim bin, HU hierarchy, stock type mapping, GI/GR chậm, queue/interface** hoặc lỗi chứng từ thực tế.
6. Lập runbook điều tra **CONFIG / MASTER_DATA / TRANSACTION / INTEGRATION / AUTHORIZATION** và chứng minh sự đúng đắn sau correction.

> **PRACTICE_CONTEXT_ID=thuong-mai.** Nguồn bài tập mô tả công ty **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam; HH-08 tính theo **chiếc**, lô **L8**, tồn đầu bằng **0** và không có giao dịch khác trong ca chính. Thuế, chiết khấu và tỷ giá của ca chính được giả định bằng **0**. Các mã HU, bin và chứng từ trong bài là mã học tập. Đây là **mô hình kiểm chứng EWM cho dữ kiện kho của case**, không phải lời khẳng định case đã nêu rõ kiểu triển khai EWM, availability group hay cấu hình ERP.

> **Giới hạn SAP:** Tên ứng dụng Fiori/SAP GUI, nghiệp vụ inbound/outbound, mapping stock type ↔ ERP stock category/storage location, posting change, hàng ở storage type tạm, embedded/decentralized EWM và thời điểm đồng bộ đều tùy release và cấu hình. Không tự đưa nghiệp vụ giả định sang production; các thay đổi HU, stock type, inventory difference và reprocessing phải được owner phê duyệt.

## 2. Ngữ nghĩa tồn kho: so một lượng hàng theo nhiều chiều

### 2.1. Các cấp tổng hợp từ chi tiết đến ERP

| Cấp/chiều | Ví dụ trong ca | Câu hỏi mà nó trả lời | Sai lầm phổ biến |
|---|---|---|---|
| **Company/Plant** | TM01, plant theo mapping thực tế | Pháp nhân/nhà máy hoặc đơn vị quản lý | Coi company code là plant/SLoc nếu chưa xác minh |
| **ERP storage location (SLoc)** | **K01** là kho của case; SLoc ERP phải xác nhận | ERP IM đang giữ bao nhiêu HH-08 ở địa điểm được chọn? | Giả định K01 luôn vừa là EWM warehouse number vừa là SLoc code |
| **EWM warehouse number** | Warehouse quản lý K01, cần tra customizing | Warehouse nào điều hành bin/HU/WT? | Gộp nhiều SLoc hoặc bỏ sót stock ở cùng warehouse |
| **Storage type/section/bin** | **A01**, **A02** là vị trí đặt HU trong case | Hàng nằm ở đâu trong kho? | Bỏ qua staging/interim bin và kết luận mất hàng |
| **Handling unit (HU)** | **HU-81**, **HU-82**, **HU-RT08** | Đơn vị đóng gói/kiện nào chứa hàng? | Cộng HU header và các dòng content thành hai lượng tồn |
| **Material / product** | **HH-08** | Loại hàng nào? | Lấy lô khác/mã thay thế bù tổng HH-08 |
| **Batch** | **L8** | Hàng thuộc lô truy xuất nào? | Cùng material nhưng khác batch vẫn coi là cùng tồn đáp ứng điều kiện |
| **EWM stock type/stock category** | Available/unrestricted; quality inspection trong nhánh thử | Hàng có được dùng/pick ngay không? | Lấy tổng vật lý làm available stock |
| **Warehouse task / activity** | Pick của **DL-81/DL-82** | Có lượng đang di chuyển/đang mở hoặc đã confirm? | Trừ lần nữa khi một message confirm bị lặp |
| **Owner/entitled party** | Đơn vị có quyền đối với HH-08 theo dữ liệu hệ thống | Hàng thuộc ai, ai được phép sử dụng? | Cộng hàng ký gửi hoặc owner khác khi đối chiếu cùng SLoc |

**Cấp bin, HU và batch là những cách nhìn của cùng các stock items, không phải ba lượng tồn cộng được với nhau.** Ví dụ **HU-81 chứa 10 chiếc lô L8 ở A01**: báo cáo “theo bin” thấy 10, “theo HU” thấy 10, “theo batch” thấy 10; **10 + 10 + 10 = 30** là cộng trùng ba lát cắt của **một** lượng vật lý 10.

### 2.2. Mô hình quan hệ dữ liệu

```mermaid
flowchart TD
    A["ERP IM: Plant + SLoc + Material + Batch + Stock Category"] --> B["Mapping EWM: warehouse, availability group / ERP stock identity"]
    B --> C["EWM stock items: material + batch + owner + stock type"]
    C --> D["Storage type/bin A01, A02 hoặc staging/interim"]
    C --> E["HU/packaging: HU-81, HU-82, HU-RT08"]
    D --> F["Warehouse task: source → destination"]
    E --> F
    F --> G["Inbound/Outbound/Returns + GR/GI/Posting Change"]
    G --> H["Posting/integration status và IM update"]
```

Hình là **sơ đồ ngữ nghĩa**, không phải bảng database hoặc mối quan hệ 1:1 của mọi hệ thống. Một HU có thể chứa **nhiều stock items**, có **HU cha–HU con**; một EWM warehouse có thể phục vụ **nhiều ERP SLoc** và một ERP SLoc có thể được gán tới EWM theo cơ chế triển khai. **Stock type availability mapping** cần đọc từ customization để biết stock của EWM tương ứng **unrestricted, quality inspection, blocked** hoặc trạng thái IM nào.

### 2.3. Những tổng số thường bị so sai cơ sở

| KPI | Cách hiểu | Có được so trực tiếp với total ERP IM không? |
|---|---|---|
| **Total EWM physical/recorded stock** | Stock items theo tất cả bin/HU/stock type trong phạm vi warehouse | **Có điều kiện**: phải map đúng plant/SLoc, batch, owner, loại stock và thời điểm |
| **EWM unrestricted stock** | Hàng ở stock type cho phép dùng theo thiết kế EWM | Chỉ so với **unrestricted ERP** sau mapping, không so với ERP total mọi category |
| **Available for picking** | Hàng đáp ứng quyền sử dụng và không bị khóa/giữ bởi yêu cầu/tác vụ khác | **Không** mặc định bằng unrestricted stock trên ERP IM |
| **Stock in quality inspection** | Có lượng vật lý, nhưng đang chờ quyết định chất lượng | So với ERP QI theo mapping, **không gộp vào available** |
| **Blocked stock** | Hàng bị khóa dùng theo rule | So theo status tương ứng; không có nghĩa mất hàng |
| **Goods in transit/staging** | Hàng đã rời bin nhưng còn trong hệ thống EWM hoặc chờ GI | Phụ thuộc thời điểm GI và storage type; không coi “không ở A02” là đã ra khỏi warehouse |
| **ERP SLoc stock** | Số tổng IM theo plant, SLoc, material, batch, category | **Không giữ thông tin HU/bin** theo cùng cách EWM; cần drill chi tiết từ EWM |

Với **nested HU**, báo cáo HU header, child HU và quants bên trong cần được hiểu theo **stock quantity một lần**, tránh cộng tổng header vào các dòng con. Với hàng đặt tại **work center/packing area, staging area hoặc interim storage type**, việc chỉ lọc **A01 + A02** không thể được dùng làm warehouse grand total ở giữa một WT chưa hoàn thành.

## 3. Thiết kế phép đối chiếu đúng phạm vi

### 3.1. Một hàng trong bảng đối chiếu cần khóa nào?

Mẫu khóa làm việc ở cấp chi tiết, điều chỉnh tùy hệ thống:

```text
System/client, warehouse, ERP plant/SLoc,
owner/entitled-to-dispose, product HH-08, batch L8,
EWM stock type, HU/stock item, storage type/bin,
base UoM EA, quantity and open/confirmed WT status,
ERP IM stock category, posting/reference documents, snapshot timestamp.
```

Khi **roll-up lên ERP storage location**, cần:

1. Giữ **cùng material HH-08 và batch L8**, quy đổi cùng base UoM **EA/chiếc**.
2. Map đúng **warehouse/availability group/EWM stock type → plant/SLoc/ERP stock category**; không đoán từ tên hiển thị.
3. Chỉ chọn **stock items thuộc scope owner và storage location** cần đối chiếu; loại trừ stock thuộc owner/plant khác theo thiết kế.
4. Cộng **net recorded stock** qua mọi bin/storage type thuộc scope, gồm staging/interim nếu có, và không cộng HU header cùng nội dung HU.
5. Tách **stock category**: unrestricted, quality inspection, blocked, returns nếu trả hàng đang chờ xử lý.
6. Chọn **cut-off thời điểm** và kiểm tra **inbound GR, outbound GI, posting changes, reversal, queues** đã hoàn tất hay chưa.

Nếu integration đang bất đồng bộ, một cách đối chiếu đúng là ghi cả **“ERP at 11/06 08:30”** và **“EWM at 11/06 08:30”** với danh sách message pending; không lấy **EWM lúc 11/06** đối chiếu **ERP lúc 12/06** mà không giải thích hoạt động đến muộn.

### 3.2. Công thức tổng ròng

Trong ca chính, tồn hàng HH-08 lô L8 cuối cùng theo đơn vị chiếc được tính:

\[
Q_{\text{cuối}} = Q_{\text{đầu}} + Q_{\text{nhập mua}} + Q_{\text{khách trả nhập lại}}
- Q_{\text{xuất giao}} + Q_{\text{điều chỉnh ròng có chứng từ}}.
\]

Với dữ kiện được cho: tồn đầu **0**, nhập mua **60+40**, xuất giao **50+25**, khách trả **5**, không có điều chỉnh ròng khác:

\[
Q_{\text{cuối}} = 0 + 60 + 40 - 50 - 25 + 5
=\boxed{30\ \text{chiếc}}.
\]

Đây là **tồn kế toán/kho sau khi các nghiệp vụ GR/GI/returns có hiệu lực hoàn tất**, không phải câu khẳng định mọi snapshot trung gian của EWM và ERP tức thời đều cùng bằng 30. Cần xác minh trạng thái chứng từ trước khi ký đối chiếu.

### 3.3. Phân biệt tổng lượng và quyền sử dụng

Theo **ca chính**, hàng khách trả **đủ điều kiện bán**, nên sau khi thực hiện đầy đủ bước nhận lại và cập nhật stock type theo quy trình, cả **30 chiếc** có thể ở trạng thái khả dụng theo giả định. Nhưng khi **RT-08 vừa mới về mà chưa có quyết định kiểm tra/posting change tương ứng**, không tự cho phép pick **5 chiếc HU-RT08**. Giữ **lượng vật lý 30** và **lượng available theo status thực tế** là hai trường khác nhau.

Trong **nhánh thử độc lập** tách HU-82 thành **35 đạt + 5 chờ kiểm** (trước các bước xuất của ca tương ứng), tổng stock vật lý vẫn **40 chiếc**, nhưng **available = 35**, **QI = 5**; không cộng kết quả này vào ca chính nếu chưa reset dataset.

## 4. Dữ kiện ca chính thuong-mai: bốn mốc kho

### 4.1. Nguồn chứng từ và HU

| Ngày thực tế | Sự kiện | Document / HU / bin | Tác động lượng HH-08 L8 |
|---|---|---|---:|
| **04/06/2026** | Nhập 60 chiếc đạt | **GR-81 → HU-81, bin A01** | **+60** |
| **07/06/2026** | Nhập 40 chiếc đạt | **GR-82 → HU-82, bin A02** | **+40** |
| **10/06/2026** | Giao 50 chiếc | **DL-81**, lấy từ **A01/HU-81** | **−50** khi GI có hiệu lực |
| **11/06/2026** | Giao 25 chiếc | **DL-82**, lấy từ **A02/HU-82** | **−25** khi GI có hiệu lực |
| **12/06/2026** | Nhận khách trả 5 chiếc | **RT-08 → HU-RT08 mới, bin A02**; tham chiếu **DL-82** | **+5** khi return receipt có hiệu lực |

Mọi sự kiện dùng cùng **product HH-08**, **batch L8** và đơn vị **chiếc**. **RT-08 được gửi lặp không phải một lần trả thứ hai**. Phiếu kho bên thuê ngoài của **DL-82** gửi về ERP vào **12/06**, sau ngày xuất thực **11/06**; cần giữ **mốc hoạt động thực**, reference chứng từ và **posting/ERP receipt time** riêng.

### 4.2. Tồn ở từng mốc sau khi chứng từ đã hoàn tất

| Cut-off sau sự kiện | HU-81 / A01 | HU-82 / A02 | HU-RT08 / A02 | Tổng HH-08 L8 tại K01 |
|---|---:|---:|---:|---:|
| Trước GR-81 | 0 | 0 | 0 | **0** |
| Sau GR-81 04/06 | **60** | 0 | 0 | **60** |
| Sau GR-82 07/06 | **60** | **40** | 0 | **100** |
| Sau DL-81 10/06 | **10** | **40** | 0 | **50** |
| Sau DL-82 11/06 | **10** | **15** | 0 | **25** |
| Sau RT-08 12/06 | **10** | **15** | **5** | **30** |

**Các bảng là snapshot logic sau khi từng movement hoàn thành**, không hàm ý WT chưa hoàn tất đã làm giảm ERP stock. Nếu theo dõi đúng trong thời gian picking, có thể có một lượng nằm ở **staging**; hãy dùng transaction status để xác định mốc tương đương.

### 4.3. Kết quả cuối theo các chiều

| Chiều báo cáo | Chi tiết | Cộng đúng |
|---|---|---:|
| **Bin** | A01 **10**; A02 **15+5=20** | **30 chiếc** |
| **HU** | HU-81 **10**; HU-82 **15**; HU-RT08 **5** | **30 chiếc** |
| **Batch** | L8, các HU hợp lệ | **30 chiếc** |
| **Material** | HH-08 | **30 chiếc** |
| **Storage location** | K01 trong ca; đối chiếu ERP SLoc được map từ EWM | **30 chiếc** sau đồng bộ và cùng stock basis |
| **Stock type** | Hàng ca chính đủ điều kiện bán sau khi return được xử lý/approved | **30 chiếc khả dụng** khi hệ thống đã chuyển đúng status |

**Không được lấy 30 ở bảng bin + 30 ở bảng HU + 30 ở batch để báo 90.** Chúng là các cách tổng hợp cùng ba **stock items/HU contents**. Đồng thời, không được gộp **5 chiếc HU-RT08** vào HU-82 chỉ vì chúng cùng nằm ở **A02** và cùng batch L8: nguồn trả hàng phải được theo dõi riêng.

### 4.4. Kiểm tra giá trị tồn như phép soát phụ

Ca thương mại còn cho **giá mua 100.000 đồng/chiếc**, cước mua **1.000.000 đồng** phân bổ cho **100 chiếc**, kể cả hàng đã bán; như vậy giá vốn mẫu sau phân bổ **110.000 đồng/chiếc**. Nếu 30 chiếc cuối kỳ đủ điều kiện và cùng cách định giá:

\[
V_{\text{K01, cuối kỳ}}=30\times(100.000+10.000)
=\boxed{3.300.000\ \text{đồng}}.
\]

Đối chiếu **quantity 30 chiếc** với IM/EWM là chính; **3,3 triệu** là phép kiểm soát **FI/MM valuation theo giả định case**, không phải giá trị mặc định của từng HU trên mọi hệ thống SAP. Cước giao khách của **VC-02** là **chi phí bán hàng**, **không** cộng vào giá nhập của HH-08. Không cộng khoản thuế giả lập của nhánh độc lập vào ca chính.

## 5. Khung đối chiếu cuối kỳ và kiểm tra theo chứng từ

### 5.1. Từ inbound đến customer return

```mermaid
flowchart TD
    A["GR-81 +60 HU-81/A01"] --> B["GR-82 +40 HU-82/A02"]
    B --> C["K01 tổng +100"]
    C --> D["DL-81: pick 50 rồi GI -50"]
    D --> E["DL-82: pick 25 rồi GI -25"]
    E --> F["K01 còn 25"]
    F --> G["RT-08: return GR +5 vào HU-RT08/A02"]
    G --> H["K01 cuối 30: A01 10, A02 20"]
    H --> I["EWM bin/HU/batch/stock type ↔ ERP IM SLoc"]
    I --> J["QC/status, posting refs và exception log"]
```

Trong quy trình EWM, có thể cần các bước **inbound delivery, unloading, goods receipt, putaway WT confirmation** trước khi hàng nằm ở A01/A02; outbound có thể gồm **warehouse request, picking WT, packing/staging, goods issue**; return có thể gồm **returns delivery, GR, inspection/posting change và putaway**. Các bước cụ thể phải được kiểm tra ở triển khai thực, không suy tất cả từ một mã GR/DL trong case.

### 5.2. Tách WT, warehouse order và material posting

| Đối tượng | Bản chất | Ảnh hưởng stock được hiểu thế nào? |
|---|---|---|
| **Warehouse task (WT)** | Công việc chuyển hàng giữa source bin/HU và destination | Có thể làm stock đổi vị trí/status trong EWM khi confirm; **không tự đồng nghĩa ERP GI** |
| **Warehouse order (WO)** | Nhóm các WT giao thực hiện cho người/thiết bị | Không phải đơn bán/hóa đơn; không trừ stock lần hai |
| **Outbound delivery/picking** | Chuẩn bị lượng theo yêu cầu xuất | Có thể pick vào staging nhưng còn trong warehouse trước GI |
| **Goods issue (GI/PGI)** | Xác nhận hàng rời phạm vi theo quy trình kho/vận chuyển | Là bước ảnh hưởng **ERP IM/SD/FI** tùy loại nghiệp vụ |
| **Customer return receipt** | Nhận hàng từ khách về kho | Tăng stock trong phạm vi khi GR đúng đã post, có thể cần quality status |
| **Posting change** | Thay đổi stock type/availability/ownership/location theo rule | Có thể đổi trạng thái mà không đổi tổng physical quantity |

Vì vậy, nếu **DL-82 đã pick 25 nhưng chưa GI**, việc A02 chỉ còn 15 ở source bin không có nghĩa ERP SLoc phải giảm 25. Cần tìm **25 chiếc ở staging/packing/interim bin hoặc HU đang di chuyển** và kiểm tra posting status.

### 5.3. Thời gian và cut-off của DL-82

Trong ca nguồn:

- **FO-82** xuất kho thực tế ngày **11/06/2026 lúc 08:30**.
- Phiếu xuất **DL-82** từ kho thuê ngoài tới ERP lúc **12/06/2026 07:30**.
- Độ trễ nhận phiếu là **23 giờ**.
- Ngày **12/06 08:00**, AR-08 được lập; **10:00**, RT-08 được nhận.

Những timestamp này phục vụ **truy vết posting và event latency**. Chúng **không thay đổi định lượng** DL-82: chỉ một lần xuất **25 chiếc**. Nếu EWM/ERP đối chiếu giữa mốc event 11/06 và mốc message 12/06, phải có **cut-off bridge/pending interface log**. Không tạo thêm delivery, WT hoặc GI vì ngày phiếu về trễ.

### 5.4. Bridge giữa tồn EWM và IM

Trong một hệ thống có asynchronous integration, bảng reconciliation nên thể hiện:

| Bước reconcile | Ví dụ | Cách xử lý |
|---|---|---|
| **EWM stock snapshot** | Stock theo bin/HU/batch/type tại cut-off | Lưu giờ, trạng thái WT và nguồn lấy |
| **Mapping sang ERP** | Plant/SLoc, stock category, owner, batch | Sử dụng rule được xác nhận, không suy từ K01 nếu chưa map |
| **ERP IM snapshot** | Unrestricted/QI/blocked theo product/batch/SLoc | Chọn cùng key/cut-off |
| **Pending GR/GI** | DL-82 event đã xảy ra nhưng interface ERP về muộn | Giải thích bridge có target status; không tự điều chỉnh inventory |
| **Posting changes** | 5 chiếc chuyển từ unrestricted sang QI trong nhánh thử | So category trước/sau, tổng physical không đổi |
| **Residual difference** | Chỉ số sau khi loại pending/mapping/reversal có chứng cứ | Phân loại nguyên nhân và correction |

Một phép so đơn giản:

\[
\Delta Q = Q_{\text{EWM sau mapping và cut-off}}
- Q_{\text{ERP IM cùng scope và cut-off}}.
\]

Chỉ khi loại bỏ được **lệch do thời điểm, stock category, open WT, owner, posted/reversed docs** mà \(\Delta Q\ne0\), mới xem xét **inventory discrepancy thực sự**. Không cho phép một journal FI hoặc một EWM inventory adjustment làm “bridge” không có chứng cứ.

## 6. Nhánh thử độc lập: tách HU-82 thành 35 đạt và 5 chờ kiểm

### 6.1. Tiền đề không được trộn với ca chính

Nguồn thực hành quy định **“đặt lại dữ liệu sau mỗi phép thử”**. Ở nhánh này, kiểm tra **HU-82 khi có 40 chiếc** trước khi xử lý việc xuất 25 chiếc của DL-82; tách hàng thành **35 chiếc đạt** và **5 chiếc chờ kiểm**. Không lấy HU-82 còn 15 chiếc ở snapshot **sau DL-82 của ca chính** rồi tiếp tục trừ/tách thêm 40. Không tự tạo mã HU con hay location mới khi nguồn chưa cấp; trong một hệ thống EWM cụ thể, cần đọc **HU contents, stock items và vị trí thực tế** sau split.

| Mặt kiểm soát | Trước nhánh thử | Sau split/status change |
|---|---:|---:|
| HH-08 lô L8 trong phạm vi HU-82 ban đầu | **40 chiếc** | **40 chiếc** |
| Stock đủ điều kiện dùng | **40 chiếc** theo tiền đề đạt | **35 chiếc** |
| Stock chờ kiểm | **0 chiếc** | **5 chiếc** |
| Tổng physical/recorded HH-08 | **40 chiếc** | **40 chiếc** |
| Chênh lệch lượng do thao tác split | — | **0 chiếc** |

Một thao tác **HU split** và một thao tác **stock type/status change** không nhất thiết là một giao dịch SAP. Có thể phải **repack/restructure HU contents** rồi làm **posting change/QM transfer** theo thiết kế. Vì vậy không lấy việc tách kiện trên màn hình làm bằng chứng 5 chiếc đã chuyển sang quality inspection stock trong ERP.

### 6.2. Đối chiếu ba nơi sau thay trạng thái

1. **EWM bin/HU:** có đủ **40 chiếc**, phân biệt được **35 available** và **5 trong stock type bị hạn chế**; không có dòng duplicate do HU parent/child.
2. **EWM stock type/availability:** 5 chiếc có status **quality inspection/pending**, không được chọn cho picking; 35 chiếc có thể dùng nếu không bị hold/allocate bởi WT khác.
3. **ERP IM:** kiểm tra stock category mapping cho **35 unrestricted + 5 quality inspection = 40** khi posting change và tích hợp đã hoàn thành, **nếu** mapping EWM↔IM của triển khai quy định cách phân loại đó.

Nếu EWM hiện **35+5** nhưng ERP vẫn hiện **40 unrestricted**, chưa chắc mất 5 chiếc. Có thể **posting change chưa truyền**, mapping availability group chưa đúng, message lỗi hoặc stock type chỉ ở cấp EWM chưa tạo ERP update theo cơ chế được cấu hình. Điều tra **document/status và queue** trước khi điều chỉnh physical inventory.

### 6.3. Hệ quả với yêu cầu pick 25

Nếu nhu cầu **DL-82 là 25 chiếc** và 35 chiếc đủ điều kiện lấy còn chưa bị giữ, thì:

\[
Q_{\text{pickable trước reserve}}=35\ge25.
\]

Sau khi lấy đủ 25 **từ phần hàng đạt**, số hàng trong phạm vi HU-82 ban đầu còn **10 available + 5 chờ kiểm = 15 chiếc**; **5 chờ kiểm không bị xuất**. Đây là kết quả của **nhánh thử tách trạng thái rồi pick**, không phải mặc định 15 chiếc HU-82 trong ca chính cũng có 5 QI. Muốn áp vào môi trường thật, phải kiểm tra HU split đã thay đổi định danh HU hay chưa.

### 6.4. Quyết định sau kiểm nghiệm

Chỉ khi **QM owner** có usage decision/approval phù hợp và hệ thống thực hiện **stock posting/status change** thì 5 chiếc chờ kiểm mới được chuyển sang available; tổng 40 chiếc trước pick vẫn không đổi. Nếu QM bác 5 chiếc, chuyển sang blocked hoặc quy trình xử lý được duyệt; **không phải một GI bán hàng**. Không tự thay đổi status chỉ để “available EWM = unrestricted ERP” khi không có cơ sở chất lượng.

**Điểm khác biệt phải nhớ:** thay **stock type** có thể đổi **quyền sử dụng** mà **không đổi tổng tồn vật lý**. Khi kiểm kê, hãy báo riêng **physical 40, unrestricted 35, QI 5**, thay vì báo “thiếu 5” do chỉ nhìn unrestricted.

## 7. Nhánh thử độc lập: WT chỉ lấy 23 trên yêu cầu 25

### 7.1. Dữ kiện và tính lượng còn mở

Trong một bản sao dữ liệu trước khi xuất DL-82, yêu cầu **pick 25 chiếc từ A02/HU-82** nhưng thực tế chỉ xác nhận **23 chiếc**:

\[
Q_{\text{open pick}}=25-23=\boxed{2\ \text{chiếc}}.
\]

Nếu bắt đầu từ **HU-82 có 40 chiếc**, chưa có outbound GI và không có movement khác:

| Nơi/trạng thái sau pick 23 (mô hình minh họa) | HH-08 L8 |
|---|---:|
| Source HU-82 ở A02 nếu WT đã chuyển 23 khỏi bin | **17 chiếc** |
| Staging/destination của WT đã xác nhận | **23 chiếc** |
| **Tổng còn trong warehouse trước GI** | **40 chiếc** |
| **Yêu cầu lấy** | **25 chiếc** |
| **Đã lấy** | **23 chiếc** |
| **Còn mở theo yêu cầu** | **2 chiếc** |

Địa chỉ staging không được nguồn cung cấp; phải tra **destination bin/HU thực tế**. Trong một số thiết kế, picking confirmation cập nhật stock từ source đến destination, trong thiết kế khác sẽ có WT trung gian hoặc thao tác packing. Điểm bất biến là **23 chiếc chưa tự biến mất khỏi IM SLoc khi chưa có GI**.

### 7.2. Nếu ERP IM vẫn thấy 40 thì không nhất thiết lệch

Trước **GI**, ERP IM có thể còn **40 chiếc**, còn báo cáo **EWM source bin A02 chỉ thấy 17**. Sai lầm phổ biến là kết luận ERP thừa **23 chiếc**. Cần cộng **17 source + 23 staging = 40** theo cùng stock basis, và ghi **WT confirmed 23, open 2**. Nếu muốn xuất đủ 25, phải hoàn thành đúng phần **2 còn mở** và thỏa điều kiện release/GI; không thể xác nhận full pick chỉ bằng việc bấm status.

Nếu nghiệp vụ cho phép **partial delivery** với quantity 23 và người chịu trách nhiệm phê duyệt, cần sửa/đồng bộ **delivery quantity, logistics và chứng từ GI** trước khi kết luận 2 còn phải xử lý như thế nào. Nguồn bài yêu cầu **“còn 2 mở”**, nên không mặc định đã được phép bỏ 2.

### 7.3. Đối chiếu WT theo trạng thái

| Trường | Kiểm tra |
|---|---|
| Warehouse request / outbound delivery | **DL-82**, yêu cầu 25, document item và batch L8 |
| WT ID, source/destination | WT nào đã confirm 23, WT nào còn open 2 |
| HU/content | Lượng ở HU-82/A02, staging HU/bin và các HU khác |
| Confirmed quantity | 23 EA, không đồng nghĩa 25 |
| Exception code/short-pick | Có short pick/partial confirmation theo business procedure không? |
| GI status | Chưa GI full 25 khi chỉ confirmed 23 |
| Remaining demand | 2 EA vẫn mở cho đến khi được xử lý hợp lệ |
| Interface messages | Không resend GI như một chuyến mới khi cùng DL-82 |

Nếu thiết bị gửi **repeated confirmation** cho cùng WT đã confirmed 23, **không cộng thành 46**. Kiểm tra reference/confirmation ID và transaction status trước khi xử lý lại.

## 8. Nhánh thử độc lập: đã pick 25 nhưng khách giảm xuống 20 trước GI

### 8.1. Đây không phải khách trả hàng RT-08

Nguồn mô tả phép thử: **đã lấy 25 chiếc** trên DL-82, nhưng khách **giảm yêu cầu xuống 20 trước xuất**, nên phải **trả 5 chiếc về A02**. Không trộn với **RT-08 ngày 12/06**: RT-08 là **hàng đã giao rồi khách trả lại**, được nhận vào **HU-RT08 mới**. Trong nhánh này, **5 chiếc chưa rời kho** vì chưa GI.

### 8.2. Bảng dòng chuyển nội bộ

Xuất phát từ **40 chiếc ở HU-82/A02** trong bản sao thử:

| Mốc | Source A02 | Staging/pick area | Total trong warehouse trước GI |
|---|---:|---:|---:|
| Trước pick | **40** | 0 | **40** |
| Đã pick 25 | **15** | **25** | **40** |
| Khách giảm xuống 20; trả 5 về A02 | **20** | **20** | **40** |
| Sau GI thực tế 20 | **20** | **0** | **20** |

Đây là **mô hình stock flow**; cách back-transfer bằng WT, reverse WT, repack hoặc putback tùy SAP setup. Không giả định HU-82 giữ nguyên packaging nếu thao tác trước đó đã split/repack; cần đọc kết quả HU contents thực tế.

### 8.3. Yêu cầu sửa đúng

1. Kiểm tra trạng thái **outbound delivery/request**: quantity ban đầu 25, quantity được khách duyệt còn **20**.
2. Đảm bảo **không có GI 25 đã post**; nếu đã GI thì không còn thuộc phép thử “trước xuất” và phải dùng correction/reversal khác.
3. Thực hiện **putback/reverse/change task** cho 5 chiếc theo cơ chế được hỗ trợ; ghi source staging và destination A02.
4. Cập nhật **delivery/pick quantity** để target shipment là **20**, không để 25 bị tính như đã giao.
5. Confirm phần pick **20 còn hợp lệ**, rồi post GI **20** một lần; so warehouse, ERP SLoc và delivery.
6. Lưu audit trail **quantity change approval, original WT và return WT**; không lập customer credit memo vì 5 chiếc chưa giao.

**Sau GI 20**, nếu không có các movement khác trong nhánh này, **HU-82/A02 còn 20 chiếc**. Không mang 20 này cộng với snapshot cuối ca chính HU-82 **15 chiếc**; hai nhánh có tiền đề và lịch sử khác nhau.

### 8.4. Sai lệch nếu chỉ sửa số trên delivery

Nếu ERP delivery đổi còn 20 nhưng WT/hàng staging vẫn giữ 25, có thể phát sinh **5 chiếc sai vị trí**, **5 chiếc không có request hợp lệ** hoặc một GI sai số. Nếu chuyển vật lý 5 chiếc về A02 nhưng không confirm WT/putback, EWM có thể vẫn coi **25 chiếc ở staging**. Cần đối chiếu **physical movement, EWM document flow và ERP delivery**; không chỉ sửa một trường số lượng cho báo cáo khớp.

## 9. Message gửi lặp: cùng tác vụ picking và cùng phiếu trả hàng

### 9.1. DL-82: scanner gửi lại xác nhận pick 25

Trong ca chính, khi xác nhận **DL-82**, máy quét **gửi lại cùng tác vụ lấy 25 chiếc**. Nếu lượt đầu đã xử lý thành công, một lượt gửi lại cùng reference **không phải lần xuất thêm 25 chiếc**.

| Trường hợp | Tồn đúng sau DL-82, trước RT-08 | Nếu hệ thống xử lý lặp sai |
|---|---:|---:|
| HU-81/A01 | 10 | 10 |
| HU-82/A02 | **15** | Có thể bị giảm sai thêm 25 hoặc tạo exception/negative quantity |
| **Warehouse total** | **25 chiếc** | Có nguy cơ 0 chiếc hoặc sai stock state |
| GI cho DL-82 | **25 chiếc một lần** | Có nguy cơ GI trùng cùng reference |

Con số **0** ở cột nguy cơ chỉ là **kết quả số học nếu trừ tiếp 25 từ tổng 25**, không phải kết quả SAP được bảo đảm; hệ thống có thể chặn, trả lỗi hoặc sinh discrepancy thay vì âm. Điều quyết định là **mỗi business picking event và GI được ghi đúng một lần** theo semantics.

Một khóa idempotency phù hợp cần gắn với **source system + delivery/item + WT/confirmation ID + event version/action**, có rule xử lý **partial confirmation và retry**. Không dùng “cùng quantity 25” để tự coi hai WT khác nhau là duplicate, vì hai WT hợp lệ có thể trùng lượng trên hai delivery khác nhau.

### 9.2. RT-08: phiếu khách trả được gửi lại

Ngày 12/06 khách trả **5 chiếc lô L8** từ **DL-82** vào **HU-RT08/A02**. Nếu nhận **cùng RT-08 gửi lại**, kết quả đúng vẫn:

\[
Q_{\text{return net}}=\boxed{5\ \text{chiếc}};
\quad Q_{\text{HU-RT08}}=\boxed{5\ \text{chiếc}}.
\]

Không tạo **HU-RT08 thứ hai**, **goods receipt thứ hai** hoặc **credit memo CM-08 thứ hai**. Một return business event có thể tương ứng cả **warehouse receipt** và **SD/FI credit**, nhưng **một lần gửi lại payload không phải một giao dịch mới**. Thực hiện kiểm tra theo **RT-08 / DL-82 / source return ID / ERP GR reference / CM-08**.

### 9.3. Điều tra partial success và retry

| Trạng thái thực tế | Cách xử lý đúng |
|---|---|
| Scanner retry nhưng WT đã confirmed, GI cũng đã post | Mark duplicate/ack theo thiết kế, **không post thêm** |
| WT confirmed nhưng GI còn pending | Theo dõi/reprocess **GI còn thiếu** theo cùng delivery, không tạo WT pick thứ hai |
| GI đã post nhưng message phản hồi bị mất | Tìm **target ERP document** và reconcile; không resend thành giao dịch khác |
| Return receipt đã post, credit chưa tạo/đang blocked | Sửa đúng SD/FI credit process, không nhận vật lý 5 chiếc lần nữa |
| Return message nhận nhưng chưa có material receipt | Kiểm tra queue và target id, post/reprocess đúng phần thiếu |
| Hai return thực sự khác nhau cho hai yêu cầu khác nhau | Không loại nhầm chỉ vì material, batch và quantity đều giống |

**Nguyên tắc:** Bằng chứng để kết luận duplicate là **tham chiếu nghiệp vụ và target document**, không phải chỉ **giá trị hoặc timestamp giống nhau**. Kiểm tra số chứng từ gốc, đảo, message correlation, posting status, warehouse task status và kết quả stock-by-HU sau xử lý.

## 10. Kiểm kê khi warehouse task còn mở: không tạo sai lệch giả

### 10.1. Vì sao phải ghi mốc kiểm kê?

Nguồn thực hành yêu cầu **“tách riêng nhánh kiểm kê khi tác vụ vẫn mở, ghi giờ chốt và hoàn tất đối chiếu trước khi duyệt chênh lệch”**. Mục tiêu là không nhầm:

- Hàng **đã được lấy ra khỏi source bin** nhưng còn ở destination/interim bin và chưa GI.
- WT **mới được tạo** nhưng **chưa confirm**; stock có thể vẫn ở source, đồng thời một lượng được **giữ cho yêu cầu**.
- WT **đã confirm một phần**, còn open quantity/exception.
- Người kiểm kê **đếm vật lý** tại một mốc nhưng hệ thống **post movement sau mốc**.
- Một HU được **repack/chuyển bin** lúc đang đếm, dẫn đến **đếm cả ở source lẫn destination** hoặc không đếm ở đâu.

Một inventory count đúng phải xác định **scope, snapshot time, trạng thái WM/EWM documents** và **người phê duyệt chênh** trước khi tạo inventory adjustment.

### 10.2. Ví dụ kiểm kê giữa lúc pick 25

Ở **nhánh thử độc lập**, trước khi GI, từ HU-82 40 chiếc ở A02, WT có thể đã confirm **23 chiếc đến staging**, còn **2 chiếc yêu cầu chưa pick**. Khi người kiểm kê chỉ đếm A02/HU-82:

| Cách nhìn | Lượng HH-08 L8 | Kết luận hợp lệ |
|---|---:|---|
| Source bin A02 sau confirmed WT | **17 chiếc** | Đúng nếu 23 đã đi đến staging |
| Destination/staging sau confirmed WT | **23 chiếc** | Hàng vẫn thuộc warehouse trước GI |
| **Toàn warehouse theo scope** | **40 chiếc** | **Không thiếu 23 chiếc** |
| Yêu cầu DL-82 chưa xử lý đủ | **2 chiếc open** | Là **lượng yêu cầu**, không phải lượng tồn bị mất |

Đây là một minh họa **có staging riêng**, không phải cam kết dữ liệu nguồn đã cấp mã staging. Nếu EWM trong triển khai thực tế ghi WT chưa confirm là stock vẫn nằm ở source, phải sử dụng **quy tắc stock ownership/location khi WT đang mở** của hệ thống đó, không tự trừ trước 23.

### 10.3. Quy trình kiểm kê an toàn

1. Chỉ định **counting area/bin/HU/stock type/batch** và thời điểm **snapshot/cut-off**.
2. Đọc danh sách **open, in-process, partially confirmed, confirmed-not-yet-GI WTs** liên quan. Kiểm tra các task chuyển vào/ra bin ngay trước và sau cut-off.
3. Theo policy, **đóng băng movement/khóa khu vực** hoặc dùng phương pháp kiểm kê hỗ trợ movement trong khi đếm có reconciliation rõ ràng; không mặc định mọi kho có thể freeze toàn bộ.
4. Đếm **HU contents** và stock không có HU, gồm hàng ở **staging/interim/work center** nếu thuộc scope; đối với HU cha/con, tránh đếm trùng bao bì và stock item.
5. Ghi **physical count** theo material/batch/stock type và HU/bin; không cộng 23 đã chuyển và 23 “open pick demand” thành 46.
6. Reconcile mọi movement xảy ra **quanh cut-off**, trừ/hoàn tác sai lệch do timing trước khi quyết định inventory difference.
7. Chỉ sau khi root cause được kiểm chứng và owner phê duyệt, sử dụng **EWM physical inventory difference posting** và xác minh ERP IM/FI impact theo cấu hình.

**Không giải quyết open WT bằng inventory adjustment.** Nếu chỉ thiếu 2 chiếc trên một yêu cầu pick 25, đó là **open demand/exception xử lý warehouse task**, không phải bằng chứng hụt 2 chiếc vật lý.

### 10.4. Phân biệt physical inventory difference với posting change

| Hoạt động | Khi nào dùng | Điều không được làm |
|---|---|---|
| **Posting change stock type** | Có 5 chiếc vẫn tồn tại nhưng cần chuyển unrestricted → QI/blocked hoặc ngược lại theo approval | Giảm total physical như hàng mất |
| **HU/bin movement** | Hàng chuyển từ A02 sang staging, trả 5 về A02, không ra khỏi kho | Ghi outbound GI/ERP inventory loss |
| **Physical inventory adjustment** | Sau count và reconciliation xác nhận thiếu/thừa vật lý thực sự | Dùng để sửa status, duplicate interface hay open WT |
| **GR/GI reversal/repost** | Một GR/GI đã hạch toán sai quantity/reference | Lập journal FI độc lập mà không sửa warehouse/source document |
| **Interface reprocessing** | Target posting chưa hoàn tất hoặc phản hồi lỗi | Gửi lại như business event mới khi target cũ đã tồn tại |

Một **chênh 5 unrestricted** có thể là một **posting change chưa đồng bộ**, không phải một inventory shortage. Đối tượng correction phải được xác định theo **đúng loại sai lệch**.

## 11. Xử lý lệch stock type và storage location

### 11.1. Cặp đối chiếu EWM–ERP IM

Ví dụ **nhánh HU-82 tách trạng thái** ở mốc có 40 chiếc, sau posting change thành công:

| Hạng mục theo cùng material/batch/cut-off | EWM theo stock type | ERP IM theo mapping đã xác minh |
|---|---:|---:|
| Available/unrestricted | **35 chiếc** | **35 chiếc** unrestricted |
| Quality inspection | **5 chiếc** | **5 chiếc** QI |
| **Tổng** | **40 chiếc** | **40 chiếc** |

Nếu ERP IM hiện **40 unrestricted + 0 QI** nhưng EWM là **35 unrestricted + 5 QI**, **tổng 40 vẫn khớp**, tuy nhiên **trạng thái không khớp**. **Không được nghiệm thu chỉ vì grand total bằng nhau**: nguy cơ ERP cho phép sử dụng 5 chiếc đáng ra đang chờ kiểm.

Ngược lại, nếu ERP và EWM cùng có **35 unrestricted + 5 QI**, nhưng EWM ghi **HU không đúng bin** hoặc batch chuyển nhầm, việc đối chiếu trạng thái ở SLoc đã đúng **vẫn không chứng minh truy xuất/putaway đã đúng**.

### 11.2. Các bước kiểm tra mapping

1. Xác định **ERP plant/storage location thật** tương ứng với K01 và EWM warehouse; không mặc định code K01 có mặt trên cả hai bảng master.
2. Xác định **availability group, EWM stock type** và cách tạo/cập nhật **ERP stock category** trên deployment.
3. Kiểm tra **owner/party entitled to dispose**, đặc biệt nếu kho có consignment hoặc logistics service provider.
4. Xác nhận **product, batch, stock identification**, base UoM và trạng thái restricted use/quality.
5. Xem **posting change document**, warehouse request/task nếu có và **GI/GR/reversal** đang pending.
6. Đọc **queue/application log/integration status** nếu hệ thống có EWM–ERP asynchronous postings; phân biệt mapping sai với message chưa chạy.
7. Kiểm tra trạng thái sau correction ở **cả EWM stock-by-bin/HU và ERP IM by SLoc/stock category**, không chỉ một màn hình.

Trong **embedded EWM** và **decentralized EWM**, cách lưu và truyền dữ liệu có khác biệt; không khẳng định luôn có qRFC queue hoặc đòi mở message monitor nếu kiến trúc không dùng cơ chế đó. Bắt đầu từ **architecture diagram và source-of-truth for posting**, sau đó chọn công cụ điều tra được triển khai hỗ trợ.

### 11.3. Trường hợp EWM đang giữ HU-RT08 ở khu vực return

HU-RT08 mang 5 chiếc **HH-08/L8** nhập từ RT-08. Nguồn cho biết **hàng trả đủ điều kiện bán**, nhưng trên một hệ thống thật return có thể cần các bước:

- Nhận/GR hàng từ customer returns delivery.
- Kiểm tra tình trạng, xác nhận batch, damage/reuse disposition.
- Đổi **stock type từ returns inspection/blocked** sang available theo decision nếu ban đầu nhận vào restricted stock.
- Putaway đến A02 hoặc bin được chỉ định, kết thúc open WT.

**Chỉ sau khi các bước bắt buộc hoàn tất**, 5 chiếc mới có thể được đưa vào **available-to-pick**. Không dùng nội dung “hàng trả đủ điều kiện bán” để bỏ qua posting change/approval nếu hệ thống thực tế vẫn đang block. Ngược lại, trong **ca chính đã hoàn tất return**, 5 chiếc này được tính vào **30 chiếc tồn**, không loại khỏi tổng chỉ vì HU mang tên RT.

### 11.4. Storage location transfer khác physical bin transfer

Chuyển HU từ **A01 sang A02** trong cùng EWM warehouse và cùng ERP plant/SLoc/stock category có thể là **chuyển vị trí vật lý**, không đổi **ERP total**. Nếu thay đổi **ERP storage location**, **owner** hoặc **availability group** theo thiết kế, có thể cần **posting change/transfer posting** và đồng bộ ERP. Vì thế:

| Loại thay đổi | Tồn theo bin | ERP SLoc | Tổng công ty |
|---|---|---|---|
| A01 → A02, cùng SLoc và stock category | Đổi bin | Có thể không đổi | Không đổi |
| Available → QI, cùng material/owner | Stock type đổi | Category đổi theo mapping | Total physical không đổi |
| Một SLoc → SLoc khác | Bin có thể không đổi hoặc đổi | Tăng/giảm giữa SLoc | Total có thể giữ nguyên |
| Goods issue ra khách | Hàng rời phạm vi warehouse | Giảm SLoc khi GI đúng | Giảm hàng tồn công ty theo rule |
| Customer return GR | Hàng vào kho | Tăng khi GR đúng | Tăng hàng tồn theo rule |

Không dùng một **bin-to-bin task** để sửa **ERP SLoc wrong mapping** nếu nghiệp vụ cần transfer posting; cũng không dùng **ERP posting change** để sửa lỗi hàng đặt nhầm bin mà không làm movement vật lý.

## 12. Đối chiếu nghiệp vụ SD, TM, MM và FI mà không cộng trùng

### 12.1. Chứng từ nào thay đổi tồn và chứng từ nào không?

| Mã nguồn | Nghiệp vụ | Tác động cần đối chiếu |
|---|---|---|
| **PO-08** | Đặt mua 100 chiếc | Cam kết mua, **chưa phải inventory receipt** |
| **GR-81** | Nhận 60 | Tăng HH-08/L8 khi GR có hiệu lực; putaway HU-81/A01 |
| **GR-82** | Nhận 40 | Tăng HH-08/L8; putaway HU-82/A02 |
| **SO-08** | Bán chịu 75 | Tạo nhu cầu xuất/giữ hàng, **không giảm physical stock ngay** |
| **DL-81** | Giao 50 | Pick/pack rồi GI 50 một lần |
| **DL-82** | Giao 25 | Pick/pack rồi GI 25 một lần; phiếu nguồn ERP nhận trễ |
| **AR-08** | Hóa đơn doanh thu 75 × 160.000 = 12.000.000 | Ghi công nợ/doanh thu theo policy, **không trừ 75 lần hai** |
| **RT-08** | Khách trả 5 | Nhập lại 5 vào HU-RT08/A02, stock type theo workflow |
| **CM-08** | Giảm công nợ 5 × 160.000 = 800.000 | Credit memo/AR, **không tự nhập hàng lần hai** |
| **IN-08** | Cước mua 1.000.000 | Tăng giá trị theo policy case, **không tăng quantity 100** |
| **FO-81/FO-82** | Chuyến vận tải giao hàng | Thông tin vận chuyển, **không tự trừ tồn nếu đã có DL/GI** |

Nhìn thấy **DL-82**, **FO-82**, **AR-08** và **WT confirmed** không có nghĩa có **bốn lần xuất kho**. Về lượng, ca chính có **hai lần goods issue vật lý: 50 và 25 chiếc**, cùng một return receipt **5 chiếc**.

### 12.2. Đối chiếu lượng và giá trị đúng định nghĩa

Với **100 chiếc nhận**, **75 chiếc đã giao**, **5 chiếc khách trả**:

\[
\text{Net sold quantity}=75-5=\boxed{70\ \text{chiếc}};
\quad \text{Closing stock}=100-70=\boxed{30\ \text{chiếc}}.
\]

Với giá vốn mẫu đã gồm cước mua **110.000 đồng/chiếc**:

\[
\text{Closing inventory}=30\times110.000=\boxed{3.300.000\ \text{đồng}},
\]

\[
\text{Net COGS}=70\times110.000=\boxed{7.700.000\ \text{đồng}}.
\]

Giá bán **160.000 đồng/chiếc**, revenue net trong ca:

\[
\text{Net revenue}=75\times160.000-5\times160.000
=\boxed{11.200.000\ \text{đồng}}.
\]

Các số tiền ở đây là **phép soát phụ giữa kho–kế toán theo giả định**, không được đưa **8.000.000 đồng khách trả ngày 20/06** vào quantity stock, và không dùng **credit memo 800.000** để cộng thêm 5 chiếc nếu GR return đã thực hiện.

### 12.3. Ngày giao, ngày ERP nhận phiếu và ngày post

Đối với DL-82:

| Loại thời gian | Dữ kiện | Dùng vào việc gì? |
|---|---|---|
| **Thời điểm xuất thực** | **11/06 08:30** | Lịch sử logistics/khả năng xác định cut-off hàng đã rời kho |
| **Thời điểm ERP nhận phiếu** | **12/06 07:30** | Đo interface latency **23 giờ** |
| **Posting date FI/IM** | Phải đọc trên document thực tế; case không định nghĩa chi tiết | Kỳ kế toán, stock ledger, cut-off và reconciliation |
| **Khách nhận/được hẹn** | FO-82 khách nhận **11/06 11:20**, hẹn duyệt **11/06 11:00** | KPI giao hàng **trễ 20 phút**, không phải inventory cut-off |

**Không lấy giờ khách nhận 11:20 làm ERP GI time**, cũng không coi ERP receipt time 12/06 07:30 là thời điểm xe xuất. Với stock reconciliation, cần xác định posting date/time thực tế và trạng thái đồng bộ. Nếu ERP phản ánh GI ở kỳ khác, đó là vấn đề **cut-off/posting** cần FI/MM owner giải thích theo chứng từ, không phải lý do xóa một lượng HH-08 từ EWM.

## 13. Ma trận chẩn đoán sai lệch và quyết định sửa

| Triệu chứng | Giả thuyết chính | Bằng chứng phân biệt | Cách xử lý |
|---|---|---|---|
| EWM chỉ A02 15, ERP vẫn 40 trong khi đã pick 25 nhưng chưa GI | Hàng 25 ở staging/interim | WT confirmed, destination stock, GI status | Đối chiếu toàn warehouse và hoàn tất đúng GI, **không điều chỉnh thiếu 25** |
| EWM/ERP tổng 40 nhưng EWM 35 available/5 QI, ERP 40 unrestricted | Posting change/stock type mapping chưa đồng bộ | EWM stock type, ERP category, queue, change doc | Reprocess đúng change hoặc sửa mapping được duyệt; không GI 5 |
| EWM hiển thị HU-81 10, HU-82 15, HU-RT08 5; ERP total 30 | Đã đúng số | Chứng từ GR/GI/RT, mapping và same cut-off | PASS sau kiểm soát status/batch |
| HU-RT08 xuất hiện 2 lần, tổng tăng 5 | Duplicate RT-08 receipt/HU | Return ID, message retry, material docs và HU create refs | Xác minh, reverse target duplicate nếu thật sự post; chặn reprocess |
| HU-82 bị trừ hai lần do scanner resend DL-82 | Duplicate WT confirm/GI hoặc report duplicate | WT IDs, delivery reference, GI target | Không post lại; sửa chứng từ thừa nếu có |
| DL-82 requested 25, confirmed pick 23 | Partial WT, **2 open** | Delivery/WT request vs confirmation | Hoàn tất 2 hoặc xử lý partial delivery có approval |
| Pick 25, đơn giảm còn 20 trước GI | 5 ở staging cần putback | WT source/destination, delivery approved 20 | Trả 5 về A02, chỉnh delivery, GI 20 |
| Chỉ lọc A01+A02 thấy thiếu hàng | Hàng ở staging hoặc interim bin | Warehouse-wide bin stock và WTs | Đưa vào reconciliation scope; sửa status/task |
| ERP còn 25 ngày 11/06, EWM biết RT 5 ngày 12/06 | Snapshot/cut-off khác | GR RT-08 timestamp và target posting status | So cùng mốc và pending postings |
| IM đúng 30 nhưng batch L8 phân bổ sai, hoặc HU nằm nhầm bin | Master/movement/genealogy sai | Material doc items, batch/HU/bin assignments | Reverse/repost/move có kiểm soát |
| IM 30, EWM 35 sau return message đến hai lần | Duplicate return hoặc EWM/ERP async | Return source key, target stock, queue | Chữa duplicate/integration đúng source |
| IM unrestricted thấp hơn EWM total đúng 5 | Có QI/blocked stock | ERP IM stock category, EWM stock type | So cùng category, không coi 5 mất |
| Bin có âm hoặc HU vượt content hợp lệ | Serial/HU/WT posting hoặc integration sai | HU item, confirmed WTs, stock difference logs | Điều tra document chain; không bù bằng journal |
| Sau vật lý kiểm kê kho và ERP lệch thật | Inventory loss/gain hoặc unmatched posting | Physical count at cut-off, WT complete, doc reconciliation | Inventory difference theo approval và FI impact kiểm chứng |

### 13.1. Phân loại theo SAP Functional

- **MASTER_DATA:** product/batch, UoM EA, HU packaging specification, bin/storage type, owner, stock-type attributes, plant/SLoc master không đúng hoặc thiếu.
- **CONFIG:** EWM warehouse–ERP SLoc mapping, availability group, EWM stock type→IM category, warehouse process type, posting-change process, exception handling sai rule đã duyệt.
- **TRANSACTION:** WT chưa confirm/confirm nhầm, GI/GR thiếu hoặc lặp, HU vào sai bin, return post hai lần, hàng chờ kiểm chưa được release.
- **INTEGRATION:** message DL-82 đến trễ, queue pending/failed, duplicate scanner/return event, ERP document được post nhưng ACK mất.
- **AUTHORIZATION/WORKFLOW:** người dùng không được QM release, approve inventory difference, hoặc sửa delivery/putback.
- **REPORTING/CUT-OFF:** lọc sai bin, SLoc, owner, stock type, batch, thời điểm; cộng trùng HU/header và quant; dùng available vs physical không đúng KPI.

Không khẳng định **CONFIG lỗi** chỉ vì mismatch 5 chiếc: nếu EWM có 5 QI còn ERP báo unrestricted do **pending posting change**, root cause có thể là **INTEGRATION**; nếu cả hai report đúng mà query chỉ lọc available, đó là **REPORTING**.

## 14. Runbook điều tra và xử lý lệch trạng thái

### 14.1. Quy trình R0–R9

```mermaid
flowchart TD
    A["R0: Xác định yêu cầu/KPI và thời điểm cut-off"] --> B["R1: Chốt plant/SLoc/warehouse, material HH-08, batch L8"]
    B --> C["R2: EWM stock items theo bin/HU/stock type/owner"]
    C --> D["R3: Open/confirmed WT, staging, pack/repack"]
    D --> E["R4: GR/GI/return và posting changes theo reference"]
    E --> F["R5: Đối chiếu ERP IM cùng scope/stock category"]
    F --> G{"Còn residual difference?"}
    G -->|Không| H["R6: Lưu evidence; trạng thái đóng"]
    G -->|Có| I["R7: Tách timing, mapping, duplicate, quantity, status"]
    I --> J["R8: Owner phê duyệt correction đúng nguồn"]
    J --> K["R9: Readback cả EWM + ERP IM/FI + document flow"]
    K --> G
```

**R0 – Chốt phạm vi**: Ghi **TM01/K01**, kỳ **06/2026**, thời điểm snapshot, product **HH-08**, batch **L8**, đơn vị **EA**, nội dung KPI (total physical, unrestricted, QI hay available-for-picking), và quy tắc cut-off. Với khóa sổ kỳ, mốc nguồn là **23:59 ngày 30/06/2026**, nhưng với phép kiểm tra **sau RT-08** có thể chụp một mốc 12/06 sau khi các posting hoàn tất; **không trộn hai snapshot**.

**R1 – Tổ chức và mapping**: Đọc **ERP plant/SLoc thật** được liên kết tới K01, warehouse number, availability group, stock type/category mappings, owner/entitled party. Ghi lại thiết kế, không suy company TM01 chính là plant.

**R2 – Lấy stock detail từ EWM**: Theo **product + batch + stock type + storage type/bin + HU**. Chọn **warehouse stock items/quants** thay vì cộng số ở dashboard HU và bin riêng rẽ.

**R3 – Task/physical location**: Kiểm tra các WT/WO **open, confirmed, partially confirmed, canceled**, source/destination, staging, packing và HU hierarchy. Đọc transaction timestamp so với cut-off.

**R4 – Document chain**: Từ **GR-81, GR-82, DL-81, DL-82, RT-08**, tìm goods movements, warehouse deliveries, WT references, GI/GR và reversal; tìm message retry nếu có.

**R5 – IM reconciliation**: Lấy stock trong **ERP IM** theo plant/SLoc, material, batch và stock category **cùng cut-off**; nếu cần, dùng **material document history** để giải thích timing bridge. Giá trị FI chỉ được so trên cùng valuation basis/period.

**R6 – Không còn residual**: So batch HU-81 **10**, HU-82 **15**, HU-RT08 **5**, bin A01 **10**, A02 **20**, warehouse **30**; xác nhận hàng trả được phép bán theo case và có kết quả stock status đúng.

**R7 – Phân loại root cause**: Nếu lệch, tách **quantity, location, batch, status, timestamp, duplicate hoặc mapping**. Ghi **một lỗi có thể có nhiều nguyên nhân** thay vì ép tất cả vào CONFIG.

**R8 – Chọn correction**: Trạng thái QM → posting change/usage decision; sai bin/HU → WT/putback; sai GI/GR → reversal/repost đúng reference; duplicate event → tìm và sửa target duplicate; physical discrepancy thật → inventory count/difference với approval; mapping sai → change request và regression.

**R9 – Readback**: Đọc lại **EWM stock/HU/bin/batch/type**, **WT status**, **ERP IM SLoc/category**, material/FI documents và **document flow**. Không đánh dấu PASS chỉ vì một thao tác báo “Success”.

### 14.2. Công cụ đọc trên SAP

| Tầng | Ví dụ giao diện ở môi trường hỗ trợ | Mục tiêu |
|---|---|---|
| **EWM stock, bin/HU, warehouse tasks** | **Warehouse Management Monitor**, ví dụ **/SCWM/MON** trên hệ thống SAP GUI có chức năng này | Stock detail, bin, HU, WTs, inbound/outbound statuses |
| **EWM inbound/outbound** | Ứng dụng **Manage/Process Inbound Deliveries**, **Outbound Delivery Orders** hoặc transactions EWM tương ứng | GR/putaway, picking/staging/GI, return reference |
| **HU content/packing** | HU monitor, packing/repacking work center | HU hierarchy, stock items và movement |
| **EWM physical inventory** | Physical inventory documents/count/difference theo deployment | Cut-off, count, approve/post differences |
| **ERP IM stock** | **MMBE**, stock overview hoặc ứng dụng Fiori phù hợp | Plant/SLoc/batch/unrestricted/QI/blocked |
| **Material movements** | **MB51**, material documents hoặc ứng dụng quản lý chứng từ vật tư | GR/GI/transfer/reversal, posting date và reference |
| **SD/returns** | Sales/outbound/returns delivery display và document flow | DL-81/DL-82/RT-08/CM-08 |
| **Integration/application logs** | EWM–ERP posting monitors, queue/application logs theo kiến trúc | Pending, failed, retried, duplicate messages |
| **FI/controlling** | FI journal/material valuation reports theo quyền | Quantity/value adjustments, G/L và fiscal period |

**Không phải mọi app/transaction đều tồn tại trong mọi bản S/4HANA.** Trong SAP S/4HANA Public Cloud, sử dụng app Fiori được cung cấp và quyền business role; trong embedded/decentralized EWM, xác minh công cụ theo kiến trúc và release. Không mở transaction sửa cấu hình/quyền khi mục tiêu chỉ là đọc chẩn đoán.

### 14.3. Kiểm soát authorization và quy trình duyệt

- **Warehouse operator** được phép confirm WT trong phạm vi, nhưng không tự chỉnh số chênh kiểm kê vượt quyền.
- **QM owner** ra quyết định 5 chiếc chờ kiểm hoặc hàng khách trả cần release; người làm putaway không mặc định được tự gỡ quality hold.
- **Inventory controller/MM** kiểm soát physical inventory count, posting differences, material documents và thời điểm khóa sổ.
- **EWM Functional/config owner** duyệt mapping stock type, availability group, warehouse process type và thay đổi customizing qua change request.
- **SD/Returns owner** duyệt thay đổi delivery quantity, customer return reference; **FI** xác nhận tác động hạch toán và kỳ.
- **Integration owner** giải quyết retry, message duplicate, queue backlog theo quy trình idempotency; không tạo transaction business mới thay cho retry.

Tách **người đếm**, **người phân tích** và **người phê duyệt chênh lệch** theo nguyên tắc kiểm soát nội bộ; không có quyền thì chuyển owner, không dùng cách tạm đổi stock type hoặc posting date để vượt block.

### 14.4. Change control và rollback có thể kiểm chứng

| Trước sửa | Sau sửa | Cần lưu |
|---|---|---|
| EWM 35 available + 5 QI, ERP 40 unrestricted | ERP 35 unrestricted + 5 QI nếu mapping và posting change áp dụng | Change document, queue target, stock type trước/sau |
| WT pick 23/25, 2 open | 25 confirmed hoặc được phê duyệt partial delivery | WT reference, exception code, delivery quantity và GI |
| Pick25, khách giảm20, 5 ở staging | Putback5, stage20, GI20 | WT reversal/putback và approved order change |
| Duplicate RT-08 đã thực sự tạo thừa GR5 | Chỉ còn 1 receipt ròng5, HU-RT08 hợp lệ | Original/reversal, return ID, FI/SD impact |
| HU-82 nhầm bin | Đúng bin A02 theo physical WT | Source/destination, HU scan, readback |
| Count xác nhận thiếu vật lý | Inventory difference đúng số và có approval | Count doc, audit trail, ERP/FI posting |

Không giả định một lỗi đã post FI có thể “rollback” chỉ bằng xóa EWM WT. Một correction có thể yêu cầu **reversal material document**, kiểm soát **FI period, tax và valuation**, và truy vết chứng từ đã downstream. Đối với SAP production, có thể phải dừng/release queue hoặc job có phê duyệt để tránh phát sinh thêm chứng từ trong lúc sửa.

## 15. Ma trận kiểm thử UAT và regression

### 15.1. Trường hợp kiểm thử chính

| Test ID | Dữ liệu/điều kiện | Kết quả kỳ vọng |
|---|---|---|
| **T01 – Mapping** | TM01/K01, HH-08/L8 và EWM warehouse | Xác định được đúng ERP plant/SLoc và stock type mapping |
| **T02 – GR-81** | Nhập 60 ở HU-81/A01 | Total **60**, đúng HU/bin/batch |
| **T03 – GR-82** | Nhập 40 ở HU-82/A02 | Total **100**, HU-81 60 + HU-82 40 |
| **T04 – DL-81** | Pick/GI 50 từ HU-81 | HU-81 còn **10**, warehouse còn **50** sau GI |
| **T05 – DL-82** | Pick/GI 25 từ HU-82 | HU-82 còn **15**, warehouse còn **25** sau GI |
| **T06 – RT-08** | Return 5 về HU-RT08/A02 | HU-RT08 **5**, warehouse total **30** |
| **T07 – Bin roll-up** | Sau RT-08 | A01 **10** + A02 **20** = **30** |
| **T08 – HU roll-up** | Sau RT-08 | HU-81 **10** + HU-82 **15** + HU-RT08 **5** = **30** |
| **T09 – Batch roll-up** | HH-08/L8 sau RT-08 | **30 chiếc**, không cộng báo cáo bin/HU lặp |
| **T10 – ERP SLoc** | Cùng cut-off, category và các postings đã đồng bộ | EWM aggregate và IM **30 chiếc** |
| **T11 – Split stock type** | HU-82 40 → 35 đạt + 5 QI trong nhánh độc lập | Physical **40**, available **35**, QI **5** |
| **T12 – Stock status mapping** | EWM35/5, ERP40/0 chưa đồng bộ | Cảnh báo **lệch category**, không adjust mất 5 |
| **T13 – Partial pick** | Request25, confirmed23 | **2 chiếc còn mở**, total warehouse trước GI không đổi |
| **T14 – Reduced delivery** | Pick25, khách giảm còn20 trước GI | Putback **5**, GI **20** một lần |
| **T15 – Duplicate DL-82** | Scanner gửi lại cùng confirmation25 | Không tạo WT/GI thứ hai, inventory không giảm thêm |
| **T16 – Duplicate RT-08** | Phiếu RT-08 gửi lại | Không có HU/GR/CM thứ hai, vẫn return net5 |
| **T17 – Late external event** | DL-82 xuất 11/06 08:30, ERP nhận 12/06 07:30 | Latency **23h**, đúng source key, không phát sinh delivery mới |
| **T18 – Open WT inventory count** | 23 đã staging, 17 còn source, 2 demand open | Count warehouse **40**, open demand không là missing stock |
| **T19 – HU hierarchy** | HU cha/con chứa cùng stock | Không cộng header và child contents hai lần |
| **T20 – Stock in interim bin** | Pick đã chuyển khỏi A02, GI pending | Warehouse total vẫn gồm staging stock trước GI |
| **T21 – QM release** | 5 chiếc QI có quyết định hợp lệ | Chuyển category/status đúng, tổng physical giữ nguyên |
| **T22 – Value reconciliation** | 30 chiếc cuối kỳ, giá mẫu 110.000 | Inventory **3.300.000 đồng**, không cộng cước bán |
| **T23 – Negative stock prevention** | Retry GI/WT gây vượt số lượng đã có | Chặn hoặc đưa exception theo cấu hình; không post trùng |
| **T24 – Cut-off/close** | Snapshot 30/06 23:59, WTs/queues đã reconcile | Tài liệu hóa mọi pending posting, không có residual chưa giải thích |

### 15.2. Tiêu chí nghiệm thu không chỉ là total 30

Đánh dấu **PASS** khi đồng thời có:

1. **HH-08 batch L8**, quantity **30 chiếc** sau ca chính, đúng warehouse/SLoc được map, đúng owner và cùng cut-off.
2. **A01 10, A02 20**; chi tiết HU-81 **10**, HU-82 **15**, HU-RT08 **5**.
3. Giữ riêng **hàng trả RT-08** và source DL-82; không có HU mới do message lặp.
4. **Stock type/category** phản ánh đúng khả năng sử dụng; 5 QI trong nhánh thử không bị đưa vào unrestricted.
5. **WT/WO và GI/GR** không bị tính hai lần; staging/interim được giải thích trong thời điểm đang pick.
6. **ERP IM** và **EWM sau mapping** khớp cùng thời điểm và status khi interface/postings đã hoàn tất; nếu chưa, có **pending bridge** rõ ràng.
7. Đối với số kiểm soát ca chính, giá trị hàng tồn **3,3 triệu đồng** theo chính sách case; FI/MM valuation có evidence, không trộn cước giao khách.
8. Có **change/incident ID, before–after, original/reversal refs, root cause, owner và phê duyệt** đối với mọi correction.

### 15.3. Mẫu nhật ký reconciliation cho người kiểm thử

| Trường | Nội dung minh họa |
|---|---|
| Case/Context | **TM-08 / thuong-mai**, chỉ nhánh warehouse K01 |
| Legal entity | **TM01** |
| EWM warehouse/ERP plant/SLoc | Điền **mapping thực tế**; case không cấp các khóa cấu hình này |
| Product/Batch/UoM | **HH-08 / L8 / EA (chiếc)** |
| Cut-off | Sau RT-08 ngày 12/06 khi postings complete, hoặc 30/06 23:59 để khóa sổ |
| Inbound | GR-81 **60** + GR-82 **40** |
| Outbound | DL-81 **50** + DL-82 **25** |
| Return | RT-08 **5** tại HU-RT08/A02 |
| EWM bin totals | A01 **10**, A02 **20** |
| EWM HU totals | HU-81 **10**, HU-82 **15**, HU-RT08 **5** |
| ERP IM total | **30** theo same scope sau sync |
| Stock type | Theo return/QM posting thực tế; không mặc định trước approval |
| Open WTs/queues | Ghi số thực tế, owner nếu đang pending |
| Expected quantity difference | **0 chiếc** |
| Expected sample inventory value | **3.300.000 đồng** theo cost policy case |
| Evidence | Material documents, delivery, WT logs, HU content, EWM stock, IM stock |
| Result | PASS/FAIL/OPEN — chỉ điền sau readback |

Trong ca chính, **không có chứng cứ nào cho phép bịa số SAP material document, EWM warehouse number hoặc HU con sau split**; điền các số ấy từ hệ thống thật nếu đã chạy lab. Không dùng số liệu *expected* làm *actual* trước khi đọc chứng từ.

## 16. Bài luyện tập

Các bài dưới đây có hai loại: **ca chính thuong-mai** (dữ kiện thật của bộ đề) và **nhánh thử độc lập** (phải reset dữ liệu trước mỗi phép thử). Không cộng các biến thể với nhau. Với mỗi câu, hãy ghi **stock basis, mốc thời gian, quantity, status, root cause và bằng chứng** trước khi xem đáp án.

### Đề A — Đối chiếu đầu/cuối theo chứng từ

TM01/K01 ban đầu có 0 HH-08. Nhập **GR-81 60** và **GR-82 40**, giao **DL-81 50** và **DL-82 25**, sau đó nhận khách trả **RT-08 5** cùng batch L8. Tính tồn cuối, tổng xuất ròng và cho biết điều kiện để số này đối chiếu được với ERP IM.

### Đề B — Tồn theo bin và HU

Sau RT-08, HU-81/A01 còn 10, HU-82/A02 còn 15, HU-RT08/A02 có 5. Hãy tính tồn theo từng bin, từng HU và batch L8. Một dashboard cộng tổng theo bin 30 với tổng theo HU 30 rồi báo 60 có đúng không?

### Đề C — Tách 35 đạt và 5 chờ kiểm

Trước DL-82, HU-82 có **40 chiếc**. Một nhánh thử tách **35 đạt và 5 chờ kiểm**; ERP IM tạm thời vẫn hiện 40 unrestricted. Hãy trình bày available stock, QI stock, physical total và nguyên nhân ban đầu cần điều tra.

### Đề D — Partial pick

Yêu cầu DL-82 pick **25 chiếc**, warehouse task chỉ confirm được **23**. Giả định 23 đã tới staging, HU-82 ban đầu 40, chưa có GI. Tính số open, source-bin residual, staging stock, warehouse physical total và IM stock expected trước GI.

### Đề E — Đổi lượng giao trước GI

Trong nhánh riêng, HU-82 có 40; đã pick 25 vào staging nhưng khách chỉ chấp nhận giao 20, và GI chưa post. Tính lượng phải trả về A02, source-bin và staging sau khi trả, source-bin sau khi GI 20. Đây có phải RT-08 không?

### Đề F — DL-82 scanner gửi lặp

DL-82 được pick và GI đúng **25 chiếc**. Scanner gửi lại cùng confirmation. Vì sao không được trừ thêm 25? Nêu ít nhất ba trường chứng cứ để nhận diện retry so với một nghiệp vụ mới.

### Đề G — RT-08 gửi lặp

RT-08 đã nhập **5 chiếc** từ DL-82 vào **HU-RT08** và đã tạo một credit memo **CM-08 800.000 đồng** theo ca chính. Nếu RT-08 được gửi lại không đổi source ID, EWM/ERP và FI/SD phải giữ kết quả nào?

### Đề H — Cắt thời điểm kiểm kê khi WT còn mở

Đang pick 23 chiếc từ HU-82 (gốc 40), 23 đã tới staging, source bin còn 17; demand vẫn open 2. Nhân viên chỉ đếm A02 và báo thiếu 23 so ERP IM 40. Cần điều tra gì trước khi phê duyệt inventory difference?

### Đề I — Stock type mismatch dù tổng bằng nhau

Trong nhánh 35 đạt/5 chờ kiểm, EWM ghi **35 unrestricted + 5 QI**, ERP IM ghi **40 unrestricted + 0 QI**, cùng thời điểm. Tính delta total và delta từng stock category. Có nên post GI 5 hay physical inventory shortage 5 không?

### Đề J — Hai loại thời gian DL-82

FO-82 thực xuất **11/06 08:30**, nhưng ERP nhận phiếu DL-82 **12/06 07:30**. Tính độ trễ, nêu loại timestamp phải dùng để điều tra giao dịch và vì sao không tạo chuyến mới.

### Đề K — Giá trị tồn cuối

Ca chính có 30 chiếc HH-08 cuối kỳ, giá mua 100.000 đồng/chiếc và cước mua 1.000.000 đồng phân bổ đều cho 100 chiếc. Tính giá vốn đơn vị, giá trị tồn cuối và giá vốn thuần của **75 đã giao − 5 khách trả**. Cước bán VC-02 có cộng vào inventory không?

### Đề L — Sai status của return

Nguồn thực hành xác nhận **5 chiếc RT-08 đủ điều kiện bán**. Trong một triển khai thử, EWM vẫn giữ HU-RT08 tại stock type returns-inspection/blocked mặc dù GR đã post và HU nằm A02. ERP total warehouse khớp 30. Có thể cho phép pick cả 30 ngay không? Nêu trình tự đúng.

### Đề M — Có 30 ở ERP nhưng sai HU

ERP SLoc và EWM warehouse tổng đều bằng 30 HH-08/L8, nhưng EWM báo HU-81 10, HU-82 20 và không có HU-RT08. Tổng số vẫn đúng. Vì sao phải mở issue? Bằng chứng nào cần tìm?

### Đề N — Phân loại correction

Hãy chọn **posting change, WT/putback, inventory difference, GI/GR reversal hoặc interface reprocessing** cho từng tình huống: (1) 5 chiếc QI cần release sau approval; (2) 5 chiếc đã pick phải trả A02 trước GI; (3) kiểm kê có chứng cứ thiếu vật lý 1 chiếc sau khi khóa WTs; (4) RT-08 GR bị ghi thừa do lặp; (5) DL-82 outbound message pending, EWM đã GI nhưng ERP chưa phản ánh.

## 17. Đáp án tự đối chiếu

**A — Ca chính:** Tồn cuối \(0+60+40-50-25+5=\boxed{30}\) chiếc; lượng xuất ròng \(75-5=\boxed{70}\) chiếc. Đối chiếu ERP IM cần cùng **material HH-08, batch L8, plant/SLoc mapping, stock category, owner, UoM EA và cut-off**; GR/GI/RT đã post hoặc có bridge pending được giải thích.

**B — Nhiều góc nhìn của một stock:** A01 **10**, A02 **15+5=20**, cộng bin **30**. HU-81 **10**, HU-82 **15**, HU-RT08 **5**, cộng HU **30**. Lô L8 **30**. Báo **60** là **double count** vì cộng tổng từ hai chiều báo cáo thay vì một tập stock items.

**C — Đổi status không mất lượng:** Total **40**, available **35**, QI **5**; ERP 40 unrestricted có thể chưa nhận posting change hoặc mapping status chưa đúng. Kiểm tra **EWM stock type/availability group, ERP stock category, posting-change log và interface status**; không kết luận thiếu 5. Nhánh này độc lập với snapshot HU-82 15 của ca chính.

**D — WT partial:** Open \(25-23=\boxed{2}\). Nếu 23 đã chuyển khỏi source: A02/HU-82 còn \(40-23=\boxed{17}\), staging **23**, warehouse \(17+23=\boxed{40}\). **ERP IM trước GI vẫn có thể là 40** cùng stock basis; không coi 23 trong staging là đã xuất khỏi kho. Nếu có confirmation/transfer logic khác, đọc source/destination thực tế.

**E — Đổi giao trước GI:** Putback \(25-20=\boxed{5}\); sau putback source \(15+5=\boxed{20}\), staging \(25-5=\boxed{20}\). Sau GI20, source còn **20** và staging **0**, trong nhánh giả định không có movement khác. Đây là **internal putback trước GI**, **không** phải khách trả hàng RT-08 đã rời kho.

**F — Retry scanner:** Cùng **DL-82/item**, cùng **WT/confirmation ID/event version** và **GI target reference** đã được xử lý không tạo lần xuất thứ hai. Giữ **25 chiếc xuất một lần**, HU-82 ca chính còn **15** sau DL-82. Tìm **source event/correlation, message status, WT confirmation và material document**; không dựa chỉ vào quantity giống nhau.

**G — Retry return:** RT-08 ròng **5 chiếc**, chỉ một **HU-RT08/A02 có 5 chiếc**, một **warehouse GR** và một **CM-08 giảm công nợ 800.000 đồng**, không tăng thêm vật lý hay ghi giảm phải thu lần nữa. Nếu one-sided partial success, chỉ xử lý phần target thiếu theo cùng source ID và readback.

**H — Kiểm kê khi WT đang xử lý:** Đọc **23 ở staging**, **17 ở source**, total **40**, 2 là **open demand**, không phải hụt tồn. Kiểm tra open/confirmed WT, source/destination, snapshot time và GI status. **Không phê duyệt inventory difference 23 chiếc** trước khi đối chiếu stock warehouse-wide theo đúng cut-off.

**I — Total bằng nhưng category sai:** EWM total **40**, ERP total **40**, \(\Delta_{\text{total}}=0\). Theo EWM trừ ERP: unrestricted \(35-40=\boxed{-5}\); QI \(5-0=\boxed{+5}\). Điều tra mapping/posting change, **không GI 5 và không tạo physical shortage 5**, vì hàng vẫn còn.

**J — Late event:** Từ **11/06 08:30** đến **12/06 07:30** là **23 giờ**. Phân biệt **actual warehouse dispatch time, ERP message receipt time, material posting time/date**. Chỉ có **một DL-82/FO-82** theo source; retry dựa cùng reference không tạo chuyến hoặc GI mới.

**K — Giá trị tồn:** Cước mua đơn vị \(1.000.000/100=\boxed{10.000}\) đồng/chiếc, giá vốn mẫu \(100.000+10.000=\boxed{110.000}\) đồng/chiếc. Tồn cuối \(30\times110.000=\boxed{3.300.000}\) đồng. Net COGS \(70\times110.000=\boxed{7.700.000}\) đồng. **Cước giao khách VC-02** theo case là **chi phí bán hàng**, không cộng vào inventory.

**L — Return còn restricted:** Không tự cho pick đủ 30 vì **5 chiếc có thể vẫn blocked**. Xác minh customer return/GR, inspection/usage decision hoặc disposition đã duyệt, posting change sang stock type có quyền dùng, ERP category sync và putaway. Sau khi đủ điều kiện và không bị WT giữ, **30 chiếc** có thể available theo giả định; trước đó available có thể chỉ **25** hoặc một số khác tùy reservation, không kết luận từ total.

**M — Tổng đúng nhưng sai HU/genealogy:** Có nguy cơ **5 chiếc từ RT-08 bị gộp nhầm vào HU-82**, mất traceability của khách trả dù total vẫn 30. Kiểm tra **RT-08 receipt HU creation/reference, HU packing/repacking WTs, batch L8, HU contents, bin A02 và document history**. Sửa movement/HU assignment theo thực tế và approval, không tăng/giảm tổng physical chỉ để tạo HU-RT08.

**N — Chọn đúng cơ chế:**

1. 5 QI đã được QM approve → **posting change/stock-type release** theo workflow, total không đổi.
2. 5 đã pick phải trả A02 trước GI → **WT putback/reversal/return movement nội bộ**, đồng thời sửa delivery quantity.
3. Thiếu vật lý 1 sau count và task reconciliation → **physical inventory difference** được duyệt, kiểm chứng FI/IM impact.
4. RT-08 đã GR thừa thực sự → **GR reversal/correction** đúng reference, xử lý HU/CM nếu bị duplicate.
5. EWM GI đã post, ERP chưa cập nhật do message pending → **interface reprocessing/reconciliation**, tìm target ERP trước khi retry; **không post GI business lần hai**.

## 18. Tài liệu chức năng và thuật ngữ

Khi triển khai, đối chiếu **SAP Help Portal cho đúng EWM release/edition và kiến trúc** ở các chủ đề sau:

- **Extended Warehouse Management – Stock and Bin Management:** stock overview, storage types/sections/bins, stock items và HU structure.
- **Handling Unit Management / Packing and Repacking:** HU contents, HU hierarchy, thay đổi HU và truy vết source–destination.
- **Warehouse Task/Order Processing:** WT creation, partial confirmation, exception codes, open tasks, picking, putaway và interim/staging stock.
- **Goods Receipt, Goods Issue and Returns in EWM:** inbound/outbound/returns documents, GR/GI posting, target ERP references và reversal.
- **Stock Types, Availability Groups and ERP Integration:** mapping EWM stock types với ERP stock categories, posting changes và owner/party entitled to dispose.
- **Physical Inventory in EWM:** count, snapshot/cut-off, open tasks, tolerance, approval, posting differences và follow-on FI/IM.
- **EWM–ERP Integration Monitoring:** queue/application logs hoặc phương pháp tương đương trong architecture, idempotent retry và status readback.
- **SAP Inventory Management and Sales/Returns Integration:** plant/SLoc, batch stock, material documents, outbound deliveries và customer returns.

Các nhóm tài liệu này là **định hướng tra cứu**, không chứng minh rằng tên transaction, availability group hoặc ID của một EWM warehouse cụ thể đã được cấu hình trong môi trường học tập. Gắn mọi thay đổi hệ thống thực với **change request, authorization và business approval**.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **EWM** | Extended Warehouse Management – quản lý kho mở rộng |
| **ERP IM** | Inventory Management – quản lý tồn kho trong ERP theo plant/SLoc/category |
| **SLoc** | Storage Location – địa điểm tồn kho trong ERP |
| **Storage bin** | Vị trí vật lý/logical chi tiết để đặt hàng trong EWM |
| **HU** | Handling Unit – đơn vị đóng gói/kiện có nội dung và mã nhận dạng |
| **Batch** | Lô hàng để truy xuất và kiểm soát điều kiện sử dụng |
| **Stock type** | Trạng thái/loại tồn theo mô hình EWM |
| **Stock category** | Phân loại tồn ở ERP IM, ví dụ unrestricted/QI/blocked |
| **Availability group** | Phân nhóm liên quan mapping/khả dụng stock giữa EWM–ERP theo thiết kế |
| **WT** | Warehouse Task – nhiệm vụ dịch chuyển/nhặt/đặt hàng |
| **WO** | Warehouse Order – nhóm warehouse tasks để thực hiện |
| **Staging/interim bin** | Khu vực hoặc vị trí tạm trong quá trình xử lý kho |
| **GR/GI** | Goods Receipt / Goods Issue – nhập/xuất hàng có hiệu lực theo chứng từ |
| **Posting change** | Thay đổi stock type/owner/location hoặc trạng thái theo nghiệp vụ |
| **Putback** | Đưa hàng đã lấy trở lại vị trí lưu trữ trước khi GI |
| **Physical inventory** | Kiểm kê vật lý, đối chiếu và duyệt difference |
| **Idempotency** | Xử lý lặp cùng business event mà không sinh posting trùng |
| **Cut-off** | Mốc thời gian/kỳ để đo và đối chiếu cùng trạng thái |
| **Readback** | Đọc lại source/target sau sửa để chứng minh kết quả thực |

## 19. Tổng kết: kiểm đúng từng chiều trước khi kết luận lệch kho

Với **TM01/K01**, hàng **HH-08 batch L8**, nguồn ca chính tháng **06/2026**:

1. Nhận **60 chiếc vào HU-81/A01**, sau đó **40 chiếc vào HU-82/A02**: tổng **100 chiếc**.
2. Giao **DL-81 50 chiếc** và **DL-82 25 chiếc** đúng một lần: tổng trong kho còn **25 chiếc** sau GI.
3. Khách trả **RT-08 5 chiếc** từ DL-82, tạo **HU-RT08/A02**: tổng cuối **30 chiếc**, gồm **A01 10, A02 20** và **HU-81 10 + HU-82 15 + HU-RT08 5**.
4. **HU, bin, batch và SLoc là các chiều nhìn cùng tồn**; không cộng các tổng nhiều chiều thành lượng mới. Theo giá vốn mẫu **110.000 đồng/chiếc**, inventory cuối **3.300.000 đồng**, không cộng freight bán.
5. Trong **nhánh tách HU-82 35 đạt/5 chờ QM**, vật lý giữ **40 chiếc**, nhưng available còn **35**; status phải đồng bộ theo mapping sang ERP, không báo thiếu 5.
6. Trong nhánh **WT 23/25**, còn **2 open**; hàng ở staging chưa GI vẫn thuộc tổng warehouse. Khi khách giảm từ **25 còn 20 trước GI**, đưa **5 về A02** bằng putback, không làm customer return.
7. **Scanner DL-82 gửi lại** và **RT-08 gửi lại** không tạo WT/GI/GR/HU/credit mới; giữ đúng reference và readback target.
8. Kiểm kê khi **WT còn mở** phải ghi giờ snapshot, xem source–destination, staging, stock category và pending postings trước khi duyệt physical inventory difference.

**Điểm quyết định:** Chỉ xem một chênh lệch là **mất/thừa hàng thật** sau khi đã loại được sai phạm vi **plant/SLoc, HU/bin, batch, owner, stock type, timestamp, open WT và ERP integration**. Một nghiệp vụ correction đúng phải sửa **đúng chứng từ, HU hoặc trạng thái nguồn**, rồi chứng minh **EWM warehouse detail ↔ ERP IM SLoc/category ↔ material/SD/FI documents** nhất quán, không nhân đôi hàng hay che tình trạng chờ kiểm.
