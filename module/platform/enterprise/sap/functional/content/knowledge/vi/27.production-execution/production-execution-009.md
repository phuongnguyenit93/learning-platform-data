# Kiểm chứng WIP, variance và settlement liên quan lệnh sản xuất

## 1. Mục tiêu bài học và ranh giới tình huống

Trong SAP, một **production order** có thể đã được xác nhận đủ các công đoạn nhưng chưa có đủ **goods receipt (GR) thành phẩm**, hoặc đã nhận thành phẩm nhưng vẫn mang **chi phí sản xuất chưa quyết toán**. Nếu đánh đồng các trạng thái này, người dùng dễ tính sai **work in process (WIP)**, **variance** hoặc chạy **settlement** trước khi các phát sinh PP/MM/CO thực sự hoàn tất.

Bài thuộc chương **Thực hiện sản xuất**, module **SAP_FUNCTIONAL**: cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là **kiểm chứng WIP, variance và settlement cho cùng một lệnh sản xuất**, từ tình trạng hiện trường, chứng từ vật tư, activity/chi phí lệnh tới số dư sau quyết toán.

**Tình huống dùng xuyên suốt:** dữ liệu thực hành **nha-may**, nhà máy **NM01**, tháng **06/2026**, múi giờ Việt Nam, nhánh **lắp ráp MO-06**. Đây là dữ liệu giả lập; bỏ qua thuế. Các nhánh phối trộn, bảo trì, lịch máy, đơn đặt hàng sản xuất riêng và thu hồi là những phép thử **độc lập**; không cộng chi phí hoặc lượng của chúng vào MO-06.

Sau bài này, người học có thể:

1. Phân biệt **sản phẩm đang làm lại**, **sản phẩm đã hoàn tất chờ nhập kho**, **sản phẩm phế** và **thành phẩm đã nhập** khi kiểm WIP.
2. Truy đúng **BOM version**, các material issues, hoạt động/làm lại và sự kiện MES tới **actual costs của MO-06**.
3. Tính và kiểm chứng **WIP tạm tại ngày 15/06**, **WIP cuối kỳ**, **giá trị nhập thành phẩm** và **variance trước settlement** theo giả định của tình huống.
4. Đối chiếu **production-order debit/credit**, tồn nguyên liệu, tồn thành phẩm, giá vốn xuất bán và **settlement receiver**, không ghi nhận chênh lệch hai lần.
5. Viết test case ngăn **confirmation gửi trùng**, chi phí làm lại trùng, goods issue trùng, chuyển trạng thái sớm và settlement trước khi nguồn đủ.
6. Lưu bằng chứng và điều kiện chấp nhận để một người kiểm độc lập **retest** cùng lệnh và cùng kỳ.

> **Nguyên tắc:** con số WIP theo tình huống là **giả định định giá cho bài tập**, không phải thuật toán mặc định của mọi phiên bản SAP. Một phép tính WIP có thể là kết quả theo dõi **tại một mốc vận hành** chứ **chưa phải bút toán FI**. Chỉ kết luận đã quyết toán khi kiểm được **calculation, actual settlement postings và số dư đối tượng nhận**.

## 2. Phân biệt ba đại lượng WIP – variance – settlement

| Khái niệm | Câu hỏi nghiệp vụ | Đối tượng và điểm kiểm |
| --- | --- | --- |
| **WIP – sản phẩm dở dang** | Phần chưa hoàn tất còn mang chi phí được định giá bao nhiêu ở ngày/kỳ đang xét? | Operation/order status; quantity dở dang; results analysis hoặc event-based posting tùy thiết kế |
| **Order actual costs** | Lệnh đã tiêu hao bao nhiêu nguyên vật liệu, hoạt động, nhân công, overhead và rework? | PP confirmations, material documents, CO line items, cost object |
| **Order credits** | Giá trị nào đã được ghi Có cho lệnh khi thành phẩm được nhập? | Production GR, quantity và valuation của finished goods |
| **Variance – chênh lệch giá thành** | Sau khi tính đủ costs và credits, phần phải phân tích/chuyển đi là bao nhiêu theo costing method? | Target/actual costs, variance calculation, production order status, result categories |
| **Settlement – quyết toán lệnh** | Phần cần kết chuyển sang receiver được duyệt đã thực sự ghi sổ chưa? | Settlement rule, run log, FI/CO document, receiver, period, order balance |
| **COGS – giá vốn xuất bán** | Giá trị hàng đã xuất cho khách trong kỳ là bao nhiêu? | Finished-goods GI/PGI và FI COGS; **không tự bằng toàn bộ actual costs của lệnh** |

### 2.1. WIP vật lý và WIP kế toán không luôn trùng

**WIP vận hành** là những đơn vị chưa hoàn tất công đoạn hoặc còn chờ làm lại; trong MO-06 ngày **15/06 có 6 bộ cần làm lại**. **90 bộ đã đạt nhưng còn chờ GR** là một tình trạng khác, không được tự cộng 90 vào 6 thành 96 bộ dở dang theo quy ước của tình huống. **4 bộ đã loại** không còn trong WIP tốt chờ hoàn thiện.

**WIP kế toán** phụ thuộc **valuation/costing method, order status, results-analysis key, settlement profile, thời điểm khóa sổ**. Trong bài thực hành NM01, riêng 6 bộ dở dang tại mốc 15/06 được định giá đơn giản theo **vật tư đã cấp cho mỗi bộ**. Đây **không** phải khẳng định SAP sẽ tự tạo journal WIP bằng đúng số đó.

### 2.2. Variance trước settlement và số dư sau settlement

Trong kịch bản này, sau khi sản xuất hoàn tất và mọi khoản chi phí hợp lệ được tập hợp:

**Residual trước settlement = Actual debits của MO-06 − Credit khi GR thành phẩm.**

Theo số liệu NM01, residual là một **variance bất lợi**. Sau khi được chấp thuận, toàn bộ variance được chuyển tới **đối tượng nhận chênh lệch đã duyệt**, khiến **số dư lệnh bằng 0** theo phạm vi của bài. Tuy nhiên cách tách các loại variance (ví dụ scrap, input quantity, activity, price) và việc có/không đánh lại giá tồn/COGS phải theo **configuration thực tế**; không tự suy từ một phép trừ duy nhất.

### 2.3. Settlement không phải công cụ chữa thiếu dữ liệu

Chạy settlement trên actual costs chưa đủ có thể cho một số dư nhìn hợp lý nhưng sai. Nếu event MES gửi trùng làm tăng nhân công hoặc vòng G1, variance sẽ sai ngay cả khi hệ thống **settle hết số dư**. Do đó cần có **pre-settlement gate**: quantities đúng, toàn bộ confirmations hợp lệ, materials/activities đủ, production GR đúng, các lỗi tích hợp được xử lý, và receiver rule được phê duyệt.

## 3. Dữ kiện nguồn của MO-06: khóa đúng BOM và đơn vị đo

### 3.1. Master data, số lượng và ngày hiệu lực

| Dữ kiện | Giá trị theo tình huống |
| --- | --- |
| Nhà máy, thời kỳ | **NM01**, **06/2026**, giờ Việt Nam |
| Production order | **MO-06**, phát hành **14/06/2026** |
| Sản phẩm và kế hoạch | **100 bộ V6** |
| BOM áp dụng | **B1** còn hiệu lực đến hết **14/06**, mỗi bộ **1 thân + 2 vòng G1** |
| Quyết định giữ BOM | **EC-06**, ký **13/06**, giữ B1 cho MO-06 dù sau đó có B2 |
| BOM sau chuyển đổi | **B2** thay 2 G1 bằng 2 G2 từ **15/06**, dùng cho lệnh mới; **không hồi tố MO-06** |
| Đơn giá vật tư | **Thân 50.000 đồng/cái; G1 5.000 đồng/vòng** |
| Tồn ban đầu riêng MO-06 | **105 thân** và **220 vòng G1** |
| Giá nhập thành phẩm | **75.000 đồng/bộ V6 tốt** |
| Thuế | Bỏ qua theo tình huống |
| Đối tượng variance | Receiver được duyệt, chuyển đủ khoản chênh; không tự phân bổ vào COGS |

**Giá vật tư định mức một bộ V6 theo BOM B1:**

~~~text
1 thân × 50.000 đồng               = 50.000 đồng
2 vòng G1 × 5.000 đồng             = 10.000 đồng
Tổng định giá vật tư cho 1 bộ      = 60.000 đồng
~~~

**Lưu ý phiên bản:** MO-06 phát hành ngày **14/06** và giữ B1 theo **EC-06**, vì thế không được thay 200 vòng G1 thành vòng G2 chỉ vì ngày **15/06** BOM mới có hiệu lực. **MO-07** là lệnh đối chứng phát hành 15/06 và dùng B2, thuộc phép kiểm phiên bản **riêng**, không cấp phát hoặc cộng chi phí vào MO-06.

### 3.2. Phát sinh theo dòng thời gian

| Ngày trong 06/2026 | Thực tế MO-06 | Điểm kiểm soát PP/MM/CO |
| --- | --- | --- |
| **14/06** | Cấp **100 thân** và **200 vòng G1, lô G-14**; nhân công **1.000.000 đồng**, overhead **500.000 đồng** | Material issues và actual cost của lệnh; đúng BOM B1 |
| **15/06** | **90 bộ đạt**, **6 bộ chờ làm lại**, **4 bộ loại**; cả **100 bộ đã qua lắp ráp** | Chưa đồng nhất hoàn tất công đoạn với GR; ghi riêng 6 dở dang |
| **16/06** | Cấp thêm **6 vòng G1 lô G-16**, thay 6 vòng cũ; thêm nhân công làm lại **120.000 đồng** | Một GI 6 vòng có chứng từ riêng; không double GI khi nhận confirmation |
| **17/06** | Tái kiểm 6: **5 đạt, 1 loại**; GR đủ **95 bộ tốt**; xuất **30 bộ thuộc nhóm đạt lần đầu** cho KH-06 qua **PX-06** | FG GR 95; stock/COGS theo 30 GI; kết thúc còn 5 bộ loại tổng |
| **Cuối kỳ 06/2026** | Không còn bộ dở dang, tính variance và settlement | Kiểm tính đủ chi phí, FG credits, receiver và số dư order |

Tình huống nêu **MES confirmation CF-16** về làm lại: ghi tại MES lúc **14:00 ngày 16/06**, tới ERP lúc **14:20** và bị gửi lặp lúc **14:25** cùng ngày. Đây là **một sự kiện làm lại**, không phải hai lần làm lại. Phải truy **source reference** giữa confirmation và phiếu cấp **6 vòng G-16 đã post riêng**.

### 3.3. Ranh giới case

Không cộng vào MO-06: dữ liệu của **MO-07**, đơn bán Make-to-Order **SO-M6**, mẻ **ME-20**, hoạt động bảo trì **PM-22**, các lệnh thu hồi khách và thử nghiệm mua vòng từ nhà cung cấp. Các nhánh đó được giả định độc lập; chi phí bảo trì **không được** cộng vào lệnh đã chốt giá thành. Chỉ xét **MO-06 và các chứng từ có reference của MO-06** khi tính giá thành ở bài này.

## 4. Sơ đồ dòng chứng từ và quan hệ tới FI/CO

~~~mermaid
flowchart TB
    M["BOM B1 + EC-06<br/>MO-06 100 bộ V6"] --> GI["Material issue<br/>100 thân + 200 G1 G-14"]
    M --> AC["Labor 1.000.000<br/>Overhead 500.000"]
    GI --> CO["MO-06 actual cost"]
    AC --> CO
    GI16["16/06: GI riêng<br/>6 vòng G1 lô G-16"] --> CO
    RW["16/06: CF-16<br/>labor 120.000"] --> DEDUP{"CF-16 14:20 và 14:25<br/>cùng event?"}
    DEDUP -->|Có| ONE["Chỉ 1 confirmation/effect<br/>không GI thêm"]
    ONE --> CO
    CO --> CALC["Actual 7.650.000 đồng<br/>chi phí lệnh đã đủ"]
    QC["Quality 17/06<br/>95 tốt + 5 loại"] --> GR["GR 95 V6<br/>95 × 75.000 = 7.125.000"]
    GR --> CALC
    CALC --> V["Variance bất lợi<br/>525.000 đồng"]
    V --> S["Settlement tới receiver<br/>được phê duyệt"]
    S --> ZERO["Order balance = 0<br/>theo giả định"]
    GR --> PGI["PX-06: GI 30 bộ<br/>COGS 2.250.000"]
    PGI --> FG["FG còn 65 bộ<br/>4.875.000 đồng"]
~~~

**Ba mạch phải đọc riêng nhưng nối cùng reference:**

1. **MM/IM → CO order:** material issues làm giảm tồn nguyên liệu và tăng chi phí vật tư gắn với lệnh, tùy account determination/valuation.
2. **PP confirmation/CO → order:** chi phí nhân công, overhead và rework tạo actual debit cho MO-06; không nhầm event MES với vật tư đã issue.
3. **Production GR → order credit → settlement → FI/CO:** FG nhận kho theo giá nhập mẫu, sau đó residual được chuyển tới variance receiver. **PX-06** là xuất thành phẩm cho khách và tác động **FG inventory/COGS**, không phải một khoản actual cost mới cần cộng vào sản xuất.

**Không bắt buộc mỗi bước vận hành phải có chứng từ FI riêng.** Trên ECC/S/4HANA, FI/CO có thể được biểu diễn khác theo loại movement, price control, event-based costing hoặc secondary postings. Trong lab phải xác minh **vật tư, order cost, accounting document và fiscal period** thực tế.

## 5. Chuẩn bị phép kiểm và cấu hình trước khi tính WIP

### 5.1. Thiết lập/đọc từ hệ thống cần xác minh

| Phân hệ | Thuộc tính cần xác minh | Vì sao ảnh hưởng WIP/variance/settlement |
| --- | --- | --- |
| **PP – Production order** | MO-06, order type, status, BOM B1, EC-06, planned/actual yield, scrap, confirmations, settlement rule | Thiếu trạng thái cho phép variance hoặc sai BOM sẽ làm lệch actual/target |
| **MM – Inventory** | Material/body/G1, valuation area, UoM, batches G-14/G-16, stock category, movement, FG price 75.000 | Định giá debit vật tư và credit FG GR |
| **CO – Actual cost** | Cost elements/accounts, activity rates, labor 1M + rework 120k, overhead 500k, sender/receiver và quantity driver | Tránh bỏ chi phí hoặc cộng một source hai lần |
| **CO – WIP** | Results analysis method/key nếu áp dụng, order status, valuation basis, period, recognition account | WIP accounting có thể khác chỉ số vật lý 360k của bài |
| **CO – Variance** | Variance calculation settings, target costs, order status, variance categories | Residual 525k chỉ là total theo giả định case |
| **CO/FI – Settlement** | Settlement profile/rule, approved receiver, fiscal year/period, ledger, FI period permissions | 525k phải chuyển đến đúng nơi và có chứng từ |
| **QM/warehouse** | Kết quả 90+5 đạt, 4+1 loại, GR 95, PX-06 30 và stock type | Không ghi kho sai sản lượng hay coi phế là thành phẩm |
| **Interface MES** | Event identity CF-16, timestamps, acknowledgments, duplicate behavior | Không tăng thêm 6 vòng/120k do replay |

**Không đặt giả định kỹ thuật ngầm:** tình huống không cho **company code, controlling area, order type, actual results-analysis key, settlement receiver account cụ thể**. Khi làm trên SAP thật, ghi các mã do client QA cung cấp vào test sheet; **không tự bịa mã tổ chức hoặc G/L** rồi xem chúng như dữ kiện NM01.

### 5.2. Thứ tự kiểm tra

~~~mermaid
flowchart TD
    PRE["Kiểm master, kỳ và BOM B1"] --> POST["Đối chiếu goods movements<br/>và MES/CO actual costs"]
    POST --> MID["Snapshot 15/06:<br/>6 dở dang / WIP tạm"]
    POST --> FIN["17/06: tái kiểm,<br/>95 GR + 5 phế"]
    MID --> FIN
    FIN --> RECON["Đối chiếu inventory, quality,<br/>actual order cost và GR credit"]
    RECON --> GATE{"Actuals đủ, no duplicate,<br/>order status phù hợp?"}
    GATE -->|Không| ERR["Phân loại lỗi + sửa tại nguồn<br/>và kiểm lại"]
    ERR --> RECON
    GATE -->|Có| VAR["Variance calculation<br/>525.000 theo case"]
    VAR --> SET["Settlement 525.000<br/>tới receiver được duyệt"]
    SET --> SIGN["Số dư order 0 và FI/CO<br/>được đối chiếu; sign-off"]
~~~

**Thứ tự bắt buộc về ý nghĩa:** không settle trước khi khép đúng vật tư, số bộ đạt/phế, nhân công, overhead và GR. Có thể chạy báo cáo sơ bộ ở các mốc sớm, nhưng chỉ **kết quả sau kiểm đủ nguồn** được dùng để khóa kỳ.

### 5.3. Các ứng dụng/giao dịch tham khảo

Tùy release và quyền, có thể dùng **CO03** để xem production order và cost/status, **MIGO/MB51** hoặc ứng dụng material document để kiểm GI/GR, **MMBE** hoặc stock reports để xem tồn, **CO11N/CO15** hoặc app xác nhận tương ứng cho confirmation, **KKAO** hoặc results-analysis apps cho WIP trong một số mô hình, **KKS1/KKS2** cho variance và **KO88/CO88** hoặc order-settlement app cho settlement. Trong S/4HANA các chức năng có thể được thực hiện qua Fiori hoặc cơ chế **event-based production costing**. **Các mã trên không bảo đảm khả dụng hay đúng quy trình của NM01**; chọn theo order category và configuration trong client thử nghiệm.

## 6. Mốc 15/06: kiểm WIP mà không nhầm với 90 bộ chờ GR

### 6.1. Tách 100 bộ qua các trạng thái

Ngày **15/06/2026**, cả 100 bộ đã qua công đoạn lắp ráp nhưng được chia:

| Trạng thái tại 15/06 | Số lượng | Cách diễn giải |
| --- | ---: | --- |
| **Đạt ban đầu, chờ nhập kho** | **90 bộ** | Đã hoàn tất tác nghiệp, **chưa tự coi là material GR** |
| **Chờ làm lại/tái kiểm** | **6 bộ** | **WIP vận hành** của mốc này |
| **Bị loại** | **4 bộ** | Scrap; không cộng vào WIP hay thành phẩm tốt |
| **Tổng đã lắp ráp** | **100 bộ** | **90 + 6 + 4 = 100**, không mất/nhân số lượng |

**Sáu bộ** là đối tượng theo dõi WIP trong bài. Giá vật tư định mức mỗi bộ theo BOM B1 là **60.000 đồng**, nên:

~~~text
WIP tạm tại mốc 15/06
= 6 bộ × 60.000 đồng/bộ
= 360.000 đồng
~~~

Đây là **quy ước định giá giản lược của tình huống**, không tự đồng nhất với actual-cost WIP mà SAP results analysis sẽ tính trên toàn order. Ở thời điểm này, actual order postings có thể còn bao gồm **toàn bộ vật tư đã issue và nhân công/overhead**, trong khi **90 bộ đạt vẫn chờ nhập kho**. Do đó không được lấy **actual debit order − FG credit tại 15/06** rồi khẳng định số đó bằng 360.000.

### 6.2. Kiểm gì trong SAP tại thời điểm giữa kỳ?

1. Xem **MO-06** có 100 bộ đã qua confirmation công đoạn, nhưng quality/result status: 90 đạt, 6 làm lại, 4 loại.
2. Kiểm material issues của **100 thân + 200 vòng G1** đã post và không bị nhân do backflush khác.
3. Chụp **order actual costs** ở thời điểm này, nhưng tách giá trị actual cost khỏi 360k WIP giản lược.
4. Kiểm **90 chưa có FG GR** nếu mốc nhập kho theo dữ kiện phải tới 17/06; không hạch toán FG GR sớm để làm WIP về 0.
5. Nếu hệ thống có calculation/recognition WIP của riêng mình, lưu **method, status, posting effect và kỳ**; không ép SAP tạo FI WIP asset 360k khi method khác.
6. Xác minh **WIP 360k không được cộng tiếp vào actual cost toàn lệnh**; nó phản ánh một phần chi phí đã có, không phải một khoản tiêu hao mới.

**Điểm kiểm tháng:** kỳ báo cáo là **06/2026**, vì vậy việc tính WIP tại 15/06 là **checkpoint trung gian**. Khi tới cuối kỳ, sau khi toàn bộ 6 bộ được tái kiểm và xử lý, **WIP còn lại theo tình huống bằng 0**. Nếu đã có bút toán ghi nhận WIP tạm ở một lần chạy giả lập, cần xử lý cập nhật/đảo theo cơ chế hợp lệ để không để lại tài sản WIP ở kỳ cuối.

## 7. Ngày 16–17/06: xác nhận làm lại một lần và chốt sản lượng

### 7.1. Confirmation CF-16 và phiếu vật tư không được nhân đôi

Ngày 16/06 có **6 bộ làm lại**, mỗi bộ thay **1 vòng G1**, tổng **6 vòng G-16**, cost **6 × 5.000 = 30.000 đồng**, và nhân công làm lại **120.000 đồng**.

**Thông tin MES bắt buộc giữ đúng:**

| Mốc thời gian | Sự kiện |
| --- | --- |
| **16/06 14:00** | MES ghi **CF-16** cho một đợt làm lại 6 bộ |
| **16/06 14:20** | ERP nhận confirmation từ MES |
| **16/06 14:25** | ERP nhận **bản gửi lại CF-16**, cùng sự kiện nguồn |

Kỳ vọng **một tác động nghiệp vụ** của CF-16: ghi nhận **6 bộ làm lại và 120.000 đồng nhân công đúng một lần**, trong khi **phiếu cấp 6 vòng G-16 đã ghi riêng** phải được **đối chiếu bằng reference**, **không tự phát sinh thêm GI 6 vòng** khi nhận confirmation.

Nếu integration trả timeout mà nguồn gửi lại CF-16, trước khi post phải kiểm **MES event identity, material document đã tồn tại, confirmation ID, order cost lines và trạng thái nguồn/đích**. **Không mặc định mọi API/IDoc SAP có chống trùng hoàn chỉnh**; cần xác định contract của tích hợp triển khai.

### 7.2. Sản lượng sau tái kiểm

Ngày **17/06**, trong **6 bộ làm lại**, **5 đạt** và **1 bị loại**. Cùng 90 bộ đạt từ trước:

~~~text
Good first pass                  90 bộ
Good after rework                 5 bộ
Total good                       95 bộ

Scrap on 15/06                   4 bộ
Scrap after rework               1 bộ
Total scrap                      5 bộ

Production processed            100 bộ
95 good + 5 scrap               100 bộ
Unfinished after 17/06            0 bộ
~~~

**Không được nhập 90 + 6 = 96 bộ tốt.** Một bộ làm lại thất bại đã thành phế; 5 bộ tốt từ rework là **một phần của 95**, không phải một đợt sản xuất bổ sung ngoài 100 bộ kế hoạch.

Tình huống yêu cầu **toàn bộ 95 bộ tốt được GR vào kho**. Các bước quality inspection/usage decision, nếu hiện diện trong SAP, phải dẫn tới material documents đúng stock category. **Một usage decision “Accept” không tự chứng minh stock posting đã hoàn tất**; kiểm quantity đủ 95 trong inventory.

### 7.3. Trạng thái production order trước khi tính variance

Cần xem **order status** và các business completion rules. Kế hoạch ban đầu 100 bộ nhưng thành phẩm tốt chỉ **95**, còn **5 scrap**. Vì vậy SAP **không nhất thiết tự đặt DLV/TECO** chỉ vì công đoạn đã xác nhận 100 hoặc GR 95. Trước bước tính variance, phải đảm bảo lệnh đạt điều kiện theo cấu hình: xác nhận scrap/rework, hoàn tất phần còn phải xử lý theo chính sách và **trạng thái được người có quyền phê duyệt**.

Không tùy tiện sửa quantity thành 100 tốt hoặc force TECO chỉ để một job chạy không lỗi; nếu cần thay đổi status, ghi rõ lý do sản lượng 95/5 và phê duyệt.

## 8. Đối chiếu vật tư và tính đúng actual costs của MO-06

### 8.1. Cân đối nguyên liệu theo lệnh

| Nguyên liệu | Tồn đầu ca | Cấp ngày 14/06 | Cấp làm lại 16/06 | Tồn cuối | Giá |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Thân** | **105 cái** | **100 cái** | 0 | **5 cái** | 50.000 đồng/cái |
| **Vòng G1** | **220 vòng** | **200 vòng, lô G-14** | **6 vòng, lô G-16** | **14 vòng** | 5.000 đồng/vòng |

~~~text
Thân issue          100 × 50.000 = 5.000.000 đồng
Vòng G1 G-14        200 ×  5.000 = 1.000.000 đồng
Vòng G1 G-16          6 ×  5.000 =    30.000 đồng
Total material                        6.030.000 đồng

Thân còn kho        105 − 100 = 5 cái
Vòng G1 còn kho     220 − 200 − 6 = 14 vòng
~~~

**Vòng đã issue là 206**, và trong cách phân loại của tình huống gồm **190 vòng ở 95 sản phẩm đạt**, **10 vòng ở 5 bộ phế** và **6 vòng bị tháo bỏ khi làm lại**. Kiểm để không nhầm 6 vòng tháo bỏ thành 6 bộ scrap mới, và không trừ thêm 6 từ tồn kho khi **GI G-16 đã post**.

### 8.2. Phân loại chi phí theo chứng từ nguồn

| Thành phần chi phí MO-06 | Cách tính/nguồn | Amount (đồng) |
| --- | --- | ---: |
| **100 thân** | 100 × 50.000 | **5.000.000** |
| **206 vòng G1** | 206 × 5.000 | **1.030.000** |
| **Nhân công ban đầu** | Confirmation/activity hợp lệ | **1.000.000** |
| **Chi phí chung ban đầu** | Overhead theo tình huống | **500.000** |
| **Nhân công làm lại** | CF-16, ghi một lần | **120.000** |
| **Tổng actual costs** | Tất cả khoản trên, không cộng WIP tạm | **7.650.000** |

**Phép tự kiểm:**

~~~text
Actual material costs       5.000.000 + 1.030.000 = 6.030.000
Labor (initial + rework)    1.000.000 +   120.000 = 1.120.000
Overhead                                            500.000
Total MO-06 actual costs                          7.650.000 đồng
~~~

Chi phí **360.000 đồng WIP tạm tại 15/06** là một cách định giá phần dở dang, **không phải cost debit mới**. Chi phí làm lại **120.000 đồng** không được nhập thêm lần nữa khi CF-16 bị replay. Cũng không cộng chi phí bảo trì hoặc mẻ sản xuất khác vào số này.

### 8.3. Kiểm CO order line items trước khi ghi settlement

Dữ liệu cần trích theo **MO-06**, fiscal period và loại cost element/account:

- Material debit từ đúng **100 thân, 200 G-14 và 6 G-16**, kèm material document/item.
- Labor debit **1.000.000** và rework labor **120.000** từ confirmation/activity records có source reference.
- Overhead debit **500.000**, không bị phân bổ lại từ job đã chạy hai lần.
- Không có cost của MO-07, ME-20, PM-22 hoặc return/thu hồi khách.
- Reversal/correction nếu có được cộng theo **signed amount**, không tính lại cost như một dòng mới.
- Nếu có settlement trước đó, tách **actual cost collection** khỏi **settlement postings** để không lấy closing credits làm chi phí giảm rồi nói material consumption sai.

**Gate PP/CO đầu vào PASS** khi total debits của MO-06 đúng **7.650.000 đồng**, có thể drill down đến từng chứng từ và không có pending MES/backflush errors ảnh hưởng actual quantity/cost.

## 9. Nhập kho 95 bộ và đối chiếu FG, COGS

### 9.1. Production GR của 95 bộ tốt

Theo giả định giá nhập **75.000 đồng/bộ**:

~~~text
Good finished goods                 95 bộ
FG standard receipt value           95 × 75.000 = 7.125.000 đồng
Production-order receipt credit                    7.125.000 đồng
~~~

Kiểm **GR material document**, stock type, plant/SLoc, production order reference và FI/CO valuation posting. Số **7.125.000** là **credit của MO-06 do nhập FG theo giá mẫu**, không phải tổng actual cost **7.650.000**.

Không nhập **5 bộ phế** thành thành phẩm đạt. Nếu có quy trình scrap/by-product riêng thì phải có cấu hình và chứng từ phù hợp; dữ kiện này không quy định giá thu hồi phế, nên **không tự lập credit cho scrap**.

### 9.2. Xuất 30 bộ cho KH-06 theo PX-06

Trong **95 bộ tốt**, ngày 17/06 đã **xuất 30 bộ thuộc nhóm đạt lần đầu**. Giá trị xuất kho theo chuẩn là:

~~~text
FG GR 95 bộ × 75.000       = 7.125.000 đồng
GI/COGS 30 bộ × 75.000     = 2.250.000 đồng
FG ending 65 bộ × 75.000   = 4.875.000 đồng
Check: 7.125.000 = 2.250.000 + 4.875.000
~~~

**Không phân bổ lại variance 525.000 đồng vào giá vốn PX-06 trong bài thử này.** Dữ liệu yêu cầu chuyển **toàn bộ 525.000** tới **receiver chênh lệch được phê duyệt**; COGS của 30 bộ và tồn thành phẩm 65 bộ đang được đối chiếu theo giá nhập chuẩn **75.000/bộ**. Trong thực tế giá vốn/tồn có thể được điều chỉnh bằng Material Ledger actual costing hoặc cơ chế khác; đó **không phải giả định của nhánh MO-06**.

### 9.3. Tránh đếm trùng giữa production costs và cost of sales

**GI vật tư 6.030.000 + nhân công/overhead 1.620.000 = 7.650.000** là **actual debits** trên MO-06. **FG receipt 7.125.000** tạo credit order và tăng inventory; **GI thành phẩm 2.250.000** chuyển giá trị từ inventory sang COGS theo giả định. Nếu cộng thẳng **7.650.000 + 7.125.000 + 2.250.000** làm tổng “chi phí của tháng”, ta đã cộng cùng giá trị trong nhiều bước chuyển hóa.

Phải phân biệt **cost flow theo đối tượng** (production order) và **financial presentation theo tài khoản** (inventory, COGS, variance receiver). Kiểm accounting documents thực và account determination thay vì suy từ nhãn chứng từ.

## 10. Tính variance bất lợi của MO-06

### 10.1. Tính sau khi đã chốt costs và quantity

**Bài toán cuối kỳ với cùng order/cùng phạm vi tiền tệ:**

~~~text
MO-06:
  Actual cost debits                  7.650.000
  Production FG GR credits            7.125.000
  Net cost before settlement          +525.000 đồng
~~~

Đây là **chênh lệch bất lợi 525.000 đồng trước quyết toán** theo giả định sản lượng tốt 95 × giá chuẩn 75.000, không có credit ngoài FG GR và không có cost phát sinh sau cut-off. **Dấu dương** ở đây biểu thị **debit residual** của order; trên report SAP cụ thể, dấu hiển thị có thể ngược theo quy ước account/costing.

### 10.2. Vì sao không tự chia 525.000 thành 5 bộ phế × 75.000?

Năm bộ phế là thực tế sản lượng, nhưng **variance 525.000** còn chịu các thành phần như tiêu hao vòng thay, nhân công làm lại, sản lượng tốt ít hơn kế hoạch, chi phí chung và cơ chế target-cost calculation. **5 × 75.000 = 375.000 đồng** không thể tự coi là toàn bộ scrap variance hoặc bắt phần chênh còn lại phải bằng một category nhất định. Các loại variance muốn giải thích phải dựa **target cost version, variance key, scrap/quantity confirmations, price và phân loại của actual SAP result**.

Ngược lại, **WIP 360.000** tính tại 15/06 không được trừ khỏi 525.000 hay cộng vào variance tháng 06: tại cuối kỳ **không còn 6 bộ dở dang**, nên WIP vật lý theo case là **0**.

### 10.3. Những dấu hiệu variance đang tính sai

| Số hoặc triệu chứng | Giả thuyết cần kiểm | Cách xác nhận |
| --- | --- | --- |
| Actual **7.500.000** thay vì 7.650.000 | Bỏ **6 vòng/30k + labor rework 120k** | GI G-16 và CF-16 |
| Actual **7.770.000** | CF-16 lặp **120k nhân công** nhưng vòng vẫn đúng | Labor CO lines, event IDs |
| Actual **7.800.000** | Replay tạo thêm **6 vòng/30k và labor 120k** | Extra GI reference, inventory G1 và CO |
| FG credit **6.750.000** | Mới ghi 90 bộ, còn thiếu **5 bộ tốt sau tái kiểm** | GR items/quality status ngày 17/06 |
| Residual **khác 525.000** dù numbers có vẻ đúng | Kỳ, currency, value, reversals, price hoặc FI/CO assignment khác | Order costs vs material/FG documents |
| WIP vẫn **360.000** ở báo cáo close cuối tháng | Chưa cập nhật trạng thái hoàn thành hoặc WIP tạm chưa được xử lý | Results analysis/event-based WIP và FI postings |

Các số 7.770.000 và 7.800.000 là **các biến thể lỗi giả định**, không phải kết quả gốc của NM01. Chỉ sửa bằng chứng từ hoặc reprocess có kiểm soát; **không ép nhập manual FI credit 120k/150k** để làm variance về 525k khi actual source vẫn trùng.

## 11. Settlement: chuyển 525.000 đúng receiver, giữ số dư lệnh bằng 0

### 11.1. Pre-settlement gate

Settlement được phép thực hiện khi các điều kiện sau được chứng minh:

1. **MO-06/BOM B1 và order status hợp lệ**: 100 bộ đã qua lắp ráp, 95 đạt, 5 scrap, 0 WIP cuối kỳ; phần còn mở được xử lý theo policy.
2. **Toàn bộ material documents**: 100 thân, 206 G1, không G2 sai phiên bản; stock cuối 5 thân/14 G1.
3. **CO actual costs**: tổng **7.650.000 đồng** và không có duplicate CF-16.
4. **FG GR**: tổng **95 bộ / 7.125.000 đồng** đúng lệnh, không ghi lẫn scrap.
5. **PX-06/COGS**: xuất 30 bộ, giá vốn chuẩn 2.250.000, không đưa variance vào giá vốn theo case.
6. **WIP close**: 0 theo kịch bản; nếu hệ thống đã ghi tài sản WIP tạm phải có xử lý kết chuyển/đảo hợp lệ.
7. **Approved settlement receiver**: đúng đối tượng nhận, rule, fiscal period 06/2026 và account assignment/authorization.
8. **Không có posting/queue treo**: backflush, MES, material issue, activities, results analysis và accounting transfer đã được kiểm.

**Không thể mặc định status TECO/DLV:** trường hợp 95 good/5 scrap cần kiểm điều kiện completion của order theo cấu hình. Nếu variance calculation bị chặn do trạng thái, phải giải quyết theo quy trình production/costing có phê duyệt.

### 11.2. Sổ T minh họa ở mức order

| MO-06 – Debit (chi phí) | Amount (đồng) | MO-06 – Credit | Amount (đồng) |
| --- | ---: | --- | ---: |
| Thân | 5.000.000 | GR 95 FG × 75.000 | 7.125.000 |
| Vòng G1 | 1.030.000 | **Settlement tới variance receiver** | **525.000** |
| Nhân công ban đầu | 1.000.000 |  |  |
| Overhead | 500.000 |  |  |
| Nhân công làm lại | 120.000 |  |  |
| **Tổng debit** | **7.650.000** | **Tổng credit** | **7.650.000** |

**Sau settlement, số dư MO-06 = 7.650.000 − 7.125.000 − 525.000 = 0 đồng** trong phạm vi giả định, nếu không có khác biệt/tài khoản/chứng từ bổ sung. Mục tiêu không phải chỉ làm order balance bằng 0 bằng bất kỳ journal nào, mà phải **chuyển đúng 525.000 sang đối tượng nhận chênh lệch đã được phê duyệt**, với logs và document linkage.

Bút toán **minh họa về ý nghĩa** khi receiver là tài khoản chênh lệch:

~~~text
Dr Approved variance/price-difference receiver   525.000
Cr Production order settlement                   525.000
~~~

Trong SAP FI/CO thực tế, cấu trúc debit/credit account, secondary postings, settlement document và receiver có thể khác. **Không ghi thủ công journal trên chỉ để thay công cụ settlement**; phải chạy đúng quy trình và đối chiếu kết quả được SAP tạo ra.

### 11.3. Chứng cứ sau quyết toán

- **Variance calculation result** cho MO-06 ở kỳ 06/2026 ghi total **525.000 bất lợi** theo cấu hình.
- **Settlement run log** cho đúng order, đúng fiscal year/period; không error hoặc skipped.
- **Settlement document và FI/CO receiver postings** liên kết order, amount **525.000**, không duplicate.
- **Order balance sau settlement** bằng **0** trong phạm vi bài; account report và cost object balance có thể có cách trình bày riêng, cần cùng selection/period.
- **FG inventory/COGS** vẫn có **65 bộ / 4.875.000** và **30 bộ / 2.250.000** theo chuẩn, không được cộng thêm variance ở case này.
- Nếu một lần GI hoặc confirmation đến **sau settlement**, mark **REVALIDATION_REQUIRED**: kiểm new actual cost, rerun variance/settlement có kiểm soát và reconcile với FI.

## 12. Ma trận test end-to-end và kịch bản lỗi

| ID | Điều kiện thực hiện | Expected result / điểm chứng minh |
| --- | --- | --- |
| **T01 – BOM validity** | MO-06 phát hành 14/06, EC-06 giữ B1 | MO-06 chỉ dùng B1/G1; không thay thành G2 ngày 15 |
| **T02 – Initial GI** | GI 100 thân và 200 G-14 | CO material debit 6.000.000, tồn còn 5 thân/20 G1 trước rework |
| **T03 – WIP checkpoint** | Snapshot ngày 15/06 | 90 đạt chờ GR + 6 dở dang + 4 loại; WIP giản lược 360k, không ghi actual cost mới |
| **T04 – Rework GI** | GI riêng 6 G1 lô G-16 | Material thêm 30k; tổng G1 issue 206, tồn G1 14 |
| **T05 – MES confirmation** | CF-16 14:20 ngày 16/06 | Rework labor 120k đúng một lần, có source reference |
| **T06 – MES replay** | CF-16 được gửi lại 14:25 | Không tăng rework quantity/labor và không GI G-16 thêm |
| **T07 – Quality close** | 17/06 kiểm 6 rework: 5 đạt, 1 loại | Total 95 good +5 scrap, WIP cuối 0 |
| **T08 – Production GR** | GR 95 FG đúng lệnh | Credit MO-06 và FG stock +7.125.000; không GR 5 scrap |
| **T09 – Customer GI** | PX-06 xuất 30 bộ tốt | FG còn 65 / 4.875.000; COGS 2.250.000 |
| **T10 – Actual cost reconciliation** | Trích CO line items | 7.650.000 gồm 6,03M vật tư và 1,62M labor/overhead |
| **T11 – Variance** | Run theo đúng order/status và kỳ | 525.000 bất lợi, không trừ WIP trung gian |
| **T12 – Settlement** | Receiver được duyệt, run không error | Chuyển 525.000, order balance 0; reference đầy đủ |
| **T13 – Late confirmation** | Một cost hợp lệ tới sau run | Không giữ sign-off cũ; xác định jobs phải rerun |
| **T14 – Period lock** | Thử settlement khi FI/CO period không cho post | FAIL/BLOCKED có lý do, không tự backdate |
| **T15 – Mixed-case guard** | Report vô tình gồm MO-07, ME-20, PM-22 | Bộ lọc/order references loại các chi phí không thuộc MO-06 |

**PASS** đòi hỏi cả **event/status, quantity, value, kỳ và document linkage**. Một job “completed” có thể bỏ qua một order hoặc không tạo FI posting như kỳ vọng, nên phải xem **object-level logs**. Nếu chưa có quyền/cấu hình phù hợp, gắn **BLOCKED** thay vì báo PASS.

### 12.1. Cách kiểm một lần replay có bị ghi trùng

Cố định reference CF-16 và xem trên ERP:

~~~text
Original: MES 16/06 14:00 → ERP 14:20
Replay:   MES same event → ERP 14:25

Expected rework confirmations effective: 1
Expected reworked quantity:              6 bộ
Expected rework labor:             120.000 đồng
Expected separately posted G-16 GI:      6 vòng
Extra GI from replay:                    0 vòng
Extra labor from replay:                 0 đồng
~~~

Nếu phát hiện **thêm labor 120.000** mà không có extra GI, actual cost sai thành **7.770.000**, variance sai thành **645.000**. Nếu **cả labor 120.000 và thêm 6 G1 trị giá 30.000** đều bị post trùng, actual cost sai thành **7.800.000**, variance sai thành **675.000**, G1 cuối còn **8 vòng** thay vì 14. Hai lỗi có nguyên nhân khác nhau; kiểm **source message → confirmation → material document → CO line item**, không sửa bằng điều chỉnh tổng không tham chiếu.

## 13. Quy trình đối chiếu giữa MM, PP, CO và FI

### 13.1. Bộ khóa truy vết

Đối với từng dòng đã post, dùng ít nhất:

~~~text
System/client + plant + production order MO-06
+ fiscal year / period + posting date
+ production version / BOM B1 + change reference EC-06
+ material/body/G1 / batch G-14 or G-16
+ material document / item / movement / UoM / quantity
+ confirmation ID / source MES event CF-16
+ cost element/account / CO order / amount / currency
+ FG GR document / item / quantity / price
+ GI reference PX-06 / stock / COGS
+ variance run / settlement document / approved receiver
+ reversal reference (nếu có) + snapshot timestamp
~~~

Các trường **company code, ledger, controlling area, account number** phải được **đọc từ hệ thống khi thực hiện**, vì tình huống NM01 không cấp mã cụ thể. Không nối các dòng chỉ vì cùng ngày và giá trị giống nhau; một order có nhiều goods movement và cost postings, nên tránh **nhân số lượng khi join quan hệ 1–n**.

### 13.2. Ma trận đối chiếu trước và sau settlement

| Trục | Expected theo NM01 | Nguồn chứng cứ |
| --- | --- | --- |
| Vật tư đầu vào | 100 thân, 206 G1; G1 G-14 200 + G-16 6 | Material issues, batch documents |
| Tồn vật tư | **5 thân**, **14 G1** | Inventory report cùng thời điểm |
| Sản lượng tốt | 90 đạt ban đầu +5 sau rework = **95** | Confirmation/quality status |
| Scrap | 4 ban đầu +1 sau rework = **5** | Quality/scrap record |
| WIP 15/06 | **6 bộ, 360.000 đồng** theo cách tính giả định | Midpoint snapshot, BOM value |
| WIP cuối 06 | **0 bộ** theo scenario; WIP FI tùy recognition method | Order status, results analysis/FI |
| Labor, overhead | 1M +120k +500k = **1,62M** | CO order line items và CF-16 |
| Material costs | 5M thân +1,03M G1 = **6,03M** | Material documents và CO |
| Total actual cost | **7,65M đồng** | Production order debit report |
| FG GR | **95 bộ / 7,125M** | Material/valuation document, order credit |
| PX-06 COGS | **30 bộ / 2,25M** | GI and FI COGS document |
| FG tồn cuối | **65 bộ / 4,875M** | Finished-goods stock/valuation |
| Variance trước settlement | **525k bất lợi** | Order residual/variance calculation |
| Settlement | **525k chuyển receiver đã duyệt** | Settlement log, FI/CO posting |
| Order balance sau settlement | **0 đồng** | Cost object report same period |

Lưu kết quả với **cùng kỳ 06/2026, cùng currency đồng, cùng order**, và đánh dấu nếu có postings vượt phạm vi giả định. Cần trình bày **amounts có dấu** trong cost object; đối chiếu gross material expenses ở FI khác với đối chiếu net order balance sau credit/settlement.

### 13.3. Lỗi phổ biến và hướng sửa

| Dấu hiệu | Điểm kiểm đầu tiên | Cách sửa nguyên tắc |
| --- | --- | --- |
| MO-06 tiêu hao G2 sau ngày 15 | BOM selection, EC-06, PO/production version | Sửa release/issue theo nghiệp vụ và authority; không đổi BOM lịch sử ngầm |
| Tồn G1 cuối 8 thay vì 14 | GI lặp 6 G-16 từ replay/backflush | Tra material doc và source event; reverse duplicate hợp lệ |
| Actual cost cao hơn 120k | CF-16 labor post hai lần | Kiểm confirmation, CO lines, reverse/correct có reference |
| WIP cuối kỳ vẫn 360k | Rework/quality completion hoặc WIP accounting cập nhật thiếu | Kiểm milestone 17/06, results analysis và downstream reversal |
| FG GR chỉ 90 bộ | Chưa ghi 5 bộ đạt sau rework | Kiểm quality/posting và nhập đủ khi thực tế hợp lệ |
| Variance khác 525k | Actual debit, FG price, currency hoặc posting period sai | So line items theo reference; không sửa receiver để che lệch |
| Settlement log completed nhưng balance còn | Order bị skip, receiver error hoặc pending postings | Đọc object-level log, correction và rerun |
| COGS bị cộng thêm một phần variance | Report phân bổ không đúng giả định thực hành | Tách COGS theo giá chuẩn và approved variance receiver |
| Order balance 0 nhưng actual bị trùng | Settlement đã chuyển cả khoản duplicate | Rà soát material/activity source và cả receiver, không chỉ order zero |

**Không sửa trực tiếp bảng FI/CO/MM hoặc lập goods issue/receipt khống** để làm khớp số. Khi cần reversal/correction, giữ **original document → reversal/new document → journal receiver** và kiểm cả số lượng lẫn giá trị sau sửa.

## 14. Bài tập: tự kiểm trước khi xem đáp án

**Phạm vi bài tập:** chỉ dùng nhánh **MO-06/NM01, 06/2026**, không cộng các nhánh độc lập trong practice. Tất cả số tiền tính bằng **đồng**, bỏ qua thuế và giả định chỉ có giao dịch đã liệt kê.

### 14.1. Dữ kiện gọn cho người làm bài

Lệnh **MO-06** sản xuất **100 bộ V6** theo **BOM B1**: mỗi bộ cần **1 thân (50.000 đồng)** và **2 vòng G1 (5.000 đồng/vòng)**. Tồn vật tư đầu là **105 thân, 220 G1**. Ngày **14/06** cấp **100 thân, 200 G1**; ghi nhân công **1.000.000** và overhead **500.000**. Ngày **15/06**, 90 bộ đạt chờ nhập, 6 chờ làm lại, 4 phế. Giả định WIP trung gian **6 × 60.000 đồng**. Ngày **16/06** cấp riêng **6 vòng G1** làm lại và ghi **120.000 đồng** nhân công một lần; MES gửi cùng confirmation CF-16 đến ERP hai lần, **14:20 và 14:25**. Ngày **17/06**, 5 trong 6 bộ làm lại đạt, 1 phế; nhập kho **95 bộ** theo giá **75.000 đồng/bộ** rồi xuất **30 bộ** cho KH-06. Cuối kỳ không còn WIP. Settlement chuyển toàn bộ variance tới receiver được duyệt; không phân bổ variance sang COGS.

**Câu hỏi:**

1. Tính **số bộ tốt, phế và còn dở dang** ngày 15/06 và 17/06. WIP tạm tại 15/06 là bao nhiêu, có cộng vào actual cost không?
2. Tính **tồn cuối thân/G1** và chứng minh **206 vòng G1** đã đi đâu theo cách phân loại tình huống.
3. Tính **actual cost MO-06** theo nhóm vật tư, nhân công, overhead và rework.
4. Tính **FG GR value**, **FG stock còn lại**, **COGS của 30 bộ** và variance trước settlement.
5. Với settlement đủ **525.000 đồng**, số dư MO-06 sẽ là bao nhiêu? Điều kiện nào bảo đảm đây là **settlement đúng** chứ không chỉ xóa số dư?
6. Nếu CF-16 được ERP ghi nhân công hai lần nhưng **6 vòng G-16 không bị xuất thêm**, actual cost và variance sẽ sai thành bao nhiêu? Chỉ ra cách phát hiện trước khi settle.
7. Nếu MO-06 vẫn còn WIP trên báo cáo cuối tháng dù không còn 6 bộ chờ làm lại, cần điều tra những đối tượng và trạng thái nào?

### 14.2. Đáp án tự đối chiếu

**Câu 1:** ngày 15/06: **90 tốt chờ GR, 6 WIP, 4 scrap** (tổng 100). WIP theo giả định = **6 × (50.000 + 2 × 5.000) = 360.000 đồng**; **không cộng** vào actual cost. Sau tái kiểm 17/06: **95 tốt (90 + 5), 5 scrap (4 + 1), WIP 0**.

**Câu 2:** tồn thân **105 − 100 = 5**; tồn G1 **220 − 200 − 6 = 14**. **206 vòng** gồm **190 ở 95 bộ tốt**, **10 ở 5 bộ phế**, **6 tháo bỏ trong rework**; đây là cân đối vật tư của tình huống, không phải 206 vòng nằm trong thành phẩm tốt.

**Câu 3:** thân **5.000.000**, vòng **206 × 5.000 = 1.030.000**, nhân công ban đầu **1.000.000**, overhead **500.000**, nhân công rework **120.000**. Tổng **7.650.000 đồng**. Chỉ có một lần cấp 6 vòng và một lần ghi 120.000.

**Câu 4:** FG GR **95 × 75.000 = 7.125.000**; FG còn **65 × 75.000 = 4.875.000**; COGS **30 × 75.000 = 2.250.000**; variance bất lợi **7.650.000 − 7.125.000 = 525.000 đồng**. Không chia khoản 525.000 cho tồn và COGS trong ca này.

**Câu 5:** order balance sau settlement = **7.650.000 − 7.125.000 − 525.000 = 0**. Vẫn phải kiểm **actual lines không trùng, calculation result, approved receiver, kỳ, settlement document, FI/CO accounting effect và object-level errors**; số dư bằng 0 riêng lẻ chưa đủ PASS.

**Câu 6:** rework labor bị tính hai lần khiến labor thêm **120.000** ngoài baseline. Actual sai = **7.770.000**, variance sai = **7.770.000 − 7.125.000 = 645.000 đồng**. Kiểm source event CF-16, hai mốc nhận 14:20/14:25, CO labor confirmations và SAP document IDs. Không ghi thêm 6 vòng để “khớp” một event đã được issue riêng.

**Câu 7:** kiểm **WIP results analysis/event-based posting, status MO-06, 95 FG GR material documents, 5 scrap/quality records, posting period/currency, WIP reversal/recognition và settlement logs**. Mốc 15/06 có WIP tạm 360k không chứng minh tháng 06 vẫn còn WIP.

## 15. Checklist nghiệm thu cho MO-06

- **Đúng phiên bản:** MO-06 phát hành 14/06 dùng **BOM B1** theo **EC-06**, không chuyển sang G2 của B2.
- **Đúng vật tư:** cấp **100 thân, 206 vòng G1**, tồn **5 thân, 14 G1**; lô G-14 và G-16 có tham chiếu riêng.
- **Đúng MES:** CF-16 lúc 14:00 tới 14:20 và gửi lặp 14:25 **chỉ có một business effect**; labor 120k và GI 6 G-16 không post trùng.
- **Đúng trạng thái:** 15/06 **90 tốt chờ GR + 6 dở dang +4 loại**; 17/06 **95 tốt +5 loại, WIP 0**.
- **Đúng WIP:** checkpoint 360k là **giá trị giản lược** của 6 bộ dở dang và **không cộng vào actual costs**; WIP cuối kỳ không còn theo ca.
- **Đúng actual cost:** 6,03M vật tư +1,12M nhân công +0,5M overhead = **7,65M đồng**.
- **Đúng nhập kho:** 95 bộ tốt ×75k = **7,125M** production GR/order credit.
- **Đúng xuất kho:** PX-06 xuất 30 bộ → **COGS 2,25M**; FG tồn **65 bộ/4,875M**.
- **Đúng variance:** bất lợi **525k trước settlement**, không gán nhãn variance category khi chưa có costing method.
- **Đúng settlement:** chuyển **525k** tới receiver đã duyệt, log và FI/CO reference rõ; order balance bằng **0**.
- **Đúng phạm vi:** không cộng MO-07, ME-20, PM-22, SO-M6 hoặc các nhánh thu hồi vào chi phí MO-06.
- **Đúng bằng chứng:** snapshots theo ngày/kỳ, batch/material documents, PP confirmations, quality/GR/GI, CO costs, settlement documents, approvals và tên người kiểm độc lập.

**Tiêu chí đạt bài học:** người học có thể tự chứng minh bằng **chứng từ PP–MM–CO–FI** rằng MO-06 có **WIP tạm 360.000 tại 15/06**, **WIP cuối kỳ 0**, **actual costs 7.650.000**, **production GR 7.125.000**, **variance bất lợi 525.000**, **settlement 525.000** và **số dư lệnh 0**, trong khi hàng tốt, phế, vật tư và COGS đều khớp và sự kiện CF-16 gửi lặp **không làm phát sinh chi phí lần thứ hai**.

