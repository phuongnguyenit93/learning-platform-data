# Xử lý hủy confirmation, đảo xuất vật tư và đảo nhập thành phẩm

## 1. Mục tiêu và bối cảnh

Trong phân hệ **SAP Production Planning / Production Execution (PP-SFC)**, khi xác nhận sản xuất, người vận hành có thể đồng thời ghi nhận ba nhóm nghiệp vụ: **confirmation** (sản lượng, phế phẩm, thời gian, hoạt động), **goods issue** vật tư cho lệnh và **goods receipt** thành phẩm từ lệnh. Một số goods movement được SAP tự sinh cùng confirmation theo cấu hình *backflush* hoặc *automatic goods receipt*; một số khác do kho ghi nhận **độc lập** bằng nghiệp vụ quản lý tồn kho. Vì thế, thao tác “hủy confirmation” và “đảo xuất/nhập kho” liên quan nhưng không đồng nghĩa.

Bài học thuộc chương **Thực hiện sản xuất** của mô-đun **SAP_FUNCTIONAL**, tập trung vào cấu hình và kiểm chứng quy trình SAP về sản xuất, kho, mua hàng, logistics, chi phí; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa **PP – MM-IM – CO – FI**, đồng thời xác định điểm cần phối hợp với **QM** hoặc **EWM** khi có tích hợp.

Sau bài này, người học có thể:

1. Phân biệt hủy confirmation với hủy material document và nhận diện chứng từ nào được tạo tự động khi xác nhận sản xuất.
2. Xác định đúng transaction và đối tượng cần hủy: **CO13** cho production order, **CORS** cho process order trong môi trường SAP GUI tương ứng.
3. Xử lý các cặp movement type thường gặp **261 → 262** (hoàn xuất vật tư) và **101 → 102** (hoàn nhập thành phẩm), tránh đảo trùng.
4. Kiểm tra tác động lên tồn kho, lượng đã xác nhận, tình trạng lệnh, giá trị tồn kho và chi phí lệnh sản xuất.
5. Lập biên bản đối chiếu theo số lệnh, confirmation number/counter, material document, fiscal year và accounting document.

**Phạm vi triển khai:** ví dụ và mã transaction theo SAP ERP/SAP S/4HANA **on-premise hoặc private edition sử dụng SAP GUI**. Tên màn hình/app và khả năng thực hiện có thể khác ở SAP S/4HANA Cloud Public Edition hoặc ứng dụng Fiori; ở các môi trường đó phải chọn app/API tương ứng theo scope và phân quyền. Ví dụ trong bài dùng dữ liệu giả lập, không phải lệnh sản xuất thực tế.

## 2. Ba loại chứng từ và mối quan hệ

### 2.1. Confirmation không phải material document

Confirmation ghi kết quả của công đoạn hoặc toàn bộ lệnh: **yield**, **scrap**, **rework**, thời gian lao động/máy, mức độ hoàn thành (*partial/final confirmation*) và người thực hiện. Trong SAP GUI, thường tạo qua **CO11N** (xác nhận công đoạn) hoặc **CO15** (xác nhận cấp lệnh), xem qua **CO14**, hủy bằng **CO13**.

Material document ghi biến động hàng tồn. Đối với production order, thường gặp:

| Movement type | Nghiệp vụ | Tác động số lượng tồn điển hình | Bản chất |
|---|---|---|---|
| **261** | Goods issue nguyên vật liệu vào production order | Giảm tồn vật tư ở plant/storage location xuất | Tiêu hao hoặc cấp vật tư cho lệnh. |
| **262** | Reversal của 261 | Tăng lại tồn vật tư tương ứng | Hoàn tác xuất vật tư. |
| **101** | Goods receipt thành phẩm từ production order | Tăng tồn thành phẩm ở nơi nhận | Nhập thành phẩm từ lệnh. |
| **102** | Reversal của 101 | Giảm lại tồn thành phẩm tương ứng | Hoàn tác nhập thành phẩm. |
| **531 / 532** | Receipt phụ phẩm / đảo receipt phụ phẩm, nếu quy trình có | Tăng / giảm tồn phụ phẩm | Chỉ áp dụng khi có nghiệp vụ by-product. |

Đây là các **cặp movement type thông dụng trong MM-IM**. Khi hủy confirmation có goods movements liên kết, hệ thống tự xác định document/movement đảo theo luồng và cấu hình thực tế. Với tích hợp đặc thù, API hoặc EWM, không được suy ra rằng mọi lần hủy confirmation sẽ sinh chính xác hai dòng 262 và 102; **dùng chứng từ thực phát sinh để kết luận**.

### 2.2. Sơ đồ chứng từ

```mermaid
flowchart TD
    O["Production order đã release"] --> C["Confirmation CO11N / CO15"]
    C --> A["Sản lượng, scrap, hoạt động, thời gian"]
    C -->|Backflush nếu bật| GI["Material document 261<br/>xuất nguyên liệu"]
    C -->|Auto GR nếu bật| GR["Material document 101<br/>nhập thành phẩm"]
    O -->|Xuất riêng từ kho| MGI["Material document 261 độc lập"]
    O -->|Nhập riêng từ kho| MGR["Material document 101 độc lập"]
    C --> CANCEL["CO13: hủy đúng confirmation"]
    CANCEL --> RAC["Đảo số lượng/hoạt động confirmation"]
    CANCEL -->|Khi linked goods movements có thể đảo| RGM["Material documents đảo liên kết"]
    MGI -->|Hủy chứng từ gốc có kiểm soát| R261["MM cancellation / 262"]
    MGR -->|Hủy chứng từ gốc có kiểm soát| R101["MM cancellation / 102"]
    RGM --> V["Hậu kiểm tồn kho, CO, FI"]
    RAC --> V
    R261 --> V
    R101 --> V
```

**Quy tắc quan trọng:** nếu 261 và 101 vốn được sinh từ confirmation, hãy ưu tiên **hủy confirmation đúng cách và kiểm tra kết quả tự đảo**. Không tự động mở MIGO hủy lại cùng material document. Ngược lại, một 261/101 được tạo trực tiếp trong MM **không nhất thiết** được CO13 đảo giúp, dù cùng tham chiếu production order.

### 2.3. Những dữ liệu cần để truy vết

| Đối tượng | Khóa nên ghi lại | Mục đích |
|---|---|---|
| Production order | Order number (AUFNR), plant | Xác định lệnh, thành phẩm, BOM và operations. |
| Confirmation | Confirmation number/group, counter, operation/sequence | Chọn chính xác lần xác nhận cần hủy; một operation có thể được xác nhận nhiều lần. |
| Material document | Document number (MBLNR), fiscal year (MJAHR), item | Xác định 261/101 và tài liệu đảo tương ứng. |
| Component / FG | Material, batch, serial number (nếu dùng), UoM | Kiểm tra số lượng từng vật tư/thành phẩm. |
| Tồn kho | Plant, storage location, stock type và special stock | Xác định đúng “ngăn” tồn phải tăng/giảm sau đảo. |
| Kế toán | Accounting document, posting date/period, company code | Đối chiếu FI/CO về giá trị và kỳ hạch toán. |

Ở SAP S/4HANA có thể xem thông tin vận động hàng từ các ứng dụng quản lý material document, báo cáo phù hợp và các CDS/API được cấp quyền; **MATDOC** và **ACDOCA** là các đối tượng kỹ thuật thường liên quan. Không cần truy vấn trực tiếp bảng cơ sở dữ liệu để thực hiện quy trình vận hành.

## 3. Phân nhánh nghiệp vụ trước khi hủy

Không nên thao tác CO13 rồi “đoán” những chứng từ còn lại. Trước tiên, phân loại cách phát sinh:

| Tình huống gốc | Confirmation | Xuất vật tư 261 | Nhập thành phẩm 101 | Cách xử lý trọng tâm |
|---|---|---|---|---|
| **A. Backflush + Auto GR** | Có | Tự động từ confirmation | Tự động từ confirmation | Hủy đúng confirmation bằng **CO13**; kiểm tra các reversal tự sinh, sau đó đối chiếu. |
| **B. Confirmation nhưng kho ghi riêng** | Có | MIGO/MM-IM độc lập | MIGO/MM-IM độc lập | CO13 cho confirmation; **hủy từng material document độc lập** bằng nghiệp vụ MM tương ứng, không đảo trùng. |
| **C. Hỗn hợp** | Có | Một phần tự động, một phần thủ công | Tự động hoặc thủ công | Xác định nguồn gốc **từng document item**; CO13 cho phần liên kết và hủy riêng phần độc lập còn tồn. |
| **D. Chỉ sửa xuất/nhập kho** | Có thể đúng | Số lượng 261 hoặc 101 sai | Confirmation vẫn đúng | Đánh giá có cần hủy confirmation không; nếu chứng từ phát sinh từ confirmation, xử lý qua luồng xác nhận phù hợp thay vì hủy rời gây lệch. |
| **E. Goods movement lỗi** | Có thể đã lưu | Chưa post hoặc nằm trong COGI/CO1P | Chưa post hoặc nằm trong COGI/CO1P | Xem error queue và chứng từ thực đã post trước, xử lý để tránh tạo/đảo trùng. |
| **F. Kho EWM quản lý** | Có | Có thể qua delivery/EWM | Có thể qua delivery/EWM | Theo luồng hủy tích hợp ERP–EWM và đảo GR/GI ở hệ thống có quyền sở hữu bước kho. |

Để xác định nhánh, mở **CO14** kiểm tra confirmation, màn hình *Goods Movements* và chứng từ tham chiếu. Mở **CO03/COOIS** theo dõi lệnh, **MB51** hoặc màn hình xem material documents để kiểm tra toàn bộ vận động vật tư gắn với lệnh. Dòng material document có tham chiếu order **chưa đủ** để kết luận nó được tự sinh từ confirmation; cần xem liên kết confirmation, thời điểm, movement và nguồn giao dịch.

## 4. Kiểm tra điều kiện trước khi đảo

### 4.1. Checklist nghiệp vụ và kỹ thuật

1. **Lệnh:** đúng production order, plant, order type, product, revision/production version và operations; không nhầm với process order.
2. **Confirmation:** xác định chính xác confirmation group/number, counter, operation, yield, scrap, activity, posting date và trạng thái hủy. Nếu lệnh có nhiều partial confirmations, không chọn nhầm lần xác nhận khác.
3. **BOM / reservation:** đối chiếu component, quantity per, unit, batch, backflush indicator và storage location; với tự động xuất, xem component đã được gán vào operation nào.
4. **Goods movements:** kiểm tra các 261, 101 (và 531 hoặc movement khác nếu có), số lượng, tình trạng posted/error và material documents liên kết.
5. **Tồn hiện tại:** thành phẩm có còn tồn cùng plant/storage location, stock type, batch/serial để hoàn nhập 101 không? Đã xuất bán, chuyển kho, dùng trong lệnh khác, đóng gói vào handling unit hoặc chuyển sang QM/EWM chưa?
6. **Kỳ hạch toán:** ngày ghi sổ có hợp lệ trong MM/FI? Nếu kỳ gốc đã khóa, thống nhất ngày và kỳ reversal được phép theo quy trình kế toán; không tự ý mở kỳ cũ.
7. **Trạng thái và kiểm soát khác:** TECO/CLSD, khóa tài liệu, QM inspection lot/usage decision, WM/EWM warehouse tasks, HU, batch/serial, thiếu quyền hoặc sự kiện tích hợp đang chờ.
8. **Bằng chứng:** chụp hoặc lưu màn hình trước khi đổi, lập bảng gốc–đảo có số confirmation, material document và số lượng.

**Chỉ thực hiện** sau khi kiểm soát sản xuất và kho đã xác nhận đúng phạm vi đảo; trong môi trường thực tế, có thể cần approval của chủ lệnh, kho và kế toán. Hủy confirmation không xóa lịch sử, và việc hủy vẫn có thể phát sinh chứng từ đảo ở kỳ hiện tại.

### 4.2. Khi thành phẩm đã được dùng ở bước sau

Nếu 101 đã nhập 8 EA nhưng 6 EA đã được giao cho khách hoặc chuyển ra location khác, 102 sẽ không thể đơn giản trừ 8 EA từ kho gốc nếu chỉ còn 2 EA khả dụng. Cần lần theo **document flow** và xử lý các nghiệp vụ phụ thuộc theo quy trình được phê duyệt (returns/reversal của giao hàng, chuyển kho, hoàn HU, trạng thái QM/EWM), sau đó mới thực hiện reversal của receipt. Không nhập số tồn giả hoặc dùng điều chỉnh 701/702 chỉ để “làm cho CO13/MIGO chạy được”.

## 5. Hủy confirmation bằng CO13

### 5.1. Các bước thao tác SAP GUI

1. Ghi lại ảnh trạng thái trước khi hủy trong **CO03** (order, operations, actual quantities, status) và **CO14** (confirmation và goods movements).
2. Vào **CO13 – Cancel Confirmation**. Nhập **confirmation number/counter** nếu đã biết; hoặc chọn theo **production order, operation/sequence** rồi tìm đúng lần xác nhận.
3. Kiểm tra **material number, operation, yield, scrap, activity/time và ngày ghi sổ**. Nếu có nhiều confirmations, chọn **chính xác counter** cần hủy. Với nhiều xác nhận phụ thuộc, đánh giá thứ tự hủy; đối với API SAP, hủy nhiều confirmations cùng lệnh cần xử lý từ counter mới nhất về cũ.
4. Xem màn hình **Goods Movements** (nếu hiển thị). Nhận diện các dòng 261/101/khác được đề xuất đảo và so với material document đã post. Không xóa/sửa dòng bằng phỏng đoán: tùy luồng, chỉnh danh sách movement trước khi save có thể khiến confirmation bị hủy nhưng không đảo tất cả nguyên liệu.
5. Nhập **lý do hủy** hoặc long text theo quy định, kiểm tra posting date và thực hiện **Save**.
6. Ghi số xác nhận kết quả và thông báo hệ thống. Kiểm tra **CO14**: confirmation gốc được đánh dấu canceled, số lượng/hoạt động đã xác nhận của lệnh được tính lại.
7. Kiểm tra **material documents đảo** ở màn hình goods movements/MB51; với posted linked movements, xác nhận reversal thực sự có số chứng từ và movement quantity chính xác.
8. Kiểm tra **COGI/CO1P** và log nếu hệ thống xử lý goods movements bất đồng bộ hoặc gặp lỗi: trạng thái confirmation bị hủy **chưa bảo đảm** mọi đảo kho đã hoàn tất.

**CO13 xử lý confirmation của production order.** Với **process order (PP-PI)**, giao dịch hủy confirmation thông dụng là **CORS**. Đối với Fiori hay API, tên chức năng và ràng buộc input khác; vẫn phải truy vết cùng confirmation number/counter và các material documents liên quan.

### 5.2. Những điều CO13 làm và không tự bảo đảm

- Hoàn tác dữ liệu xác nhận (yield, scrap, thời gian/activities liên quan đến xác nhận) và cập nhật số lượng/trạng thái xác nhận.
- Có thể sinh đối ứng cho **goods movements gắn trực tiếp với confirmation**, theo cấu hình backflush/auto GR, trạng thái stock và xử lý lỗi.
- **Không phải** lệnh xóa production order, xóa BOM, xóa reservation, xóa lịch sử tài liệu hay hoàn tác toàn bộ chuỗi bán hàng và kho downstream.
- **Không mặc nhiên** đảo mọi 261/101 do người dùng đã post độc lập bằng MM-IM chỉ vì chúng tham chiếu cùng order.
- Không có nghĩa lệnh tự chuyển về **CRTD**, **REL** hoặc tự bỏ **TECO/CLSD**. Cần kiểm tra status thực và các thao tác quản lý lệnh riêng nếu cần.

Nếu hủy nhầm confirmation, không có “undo hủy” giống việc khôi phục bản ghi bị xóa. Theo nghiệp vụ, thường phải **tạo lại confirmation đúng** bằng transaction/app thích hợp; việc tái tạo có thể phát sinh goods movements mới nên phải đối chiếu toàn bộ trước khi post.

## 6. Đảo xuất vật tư 261 thành 262

### 6.1. Khi nào cần thực hiện riêng?

Ví dụ kho thực hiện **MIGO – Goods Issue** theo lệnh với movement 261 (hoặc nghiệp vụ MM thay thế) sau khi bộ phận sản xuất đã confirmation, và dòng xuất đó **không thuộc goods movements tự sinh cùng confirmation**. CO13 không bảo đảm sẽ đảo chứng từ độc lập này.

Sau khi rà soát nguồn gốc, đối với chứng từ 261 **được phép hủy riêng**:

1. Tìm material document gốc bằng **MB51**, trong **CO03** hoặc màn hình **Display Material Document**; ghi document number và **fiscal year**.
2. Vào **MIGO – Cancellation** (hoặc chức năng hủy chứng từ vật tư tương ứng), chọn **Material Document** và tham chiếu **số/năm của chứng từ gốc**.
3. Kiểm tra hệ thống đề xuất dòng reversal tương ứng 262: material, plant, storage location, batch, special stock, quantity, UoM, production order và posting date.
4. Nếu chứng từ có nhiều item, xác định phạm vi hủy khả dụng; không hủy cả document nếu mục tiêu chỉ điều chỉnh một phần mà giao dịch hủy không hỗ trợ.
5. Post, ghi material document đảo, rồi đối chiếu tồn, giá trị và lượng rút vật tư theo order.

Trong SAP chuẩn, **262** làm tăng lại tồn kho của vật tư ở vị trí phù hợp và giảm lượng tiêu hao ròng gắn với production order. Tuy nhiên, hoàn xuất **không có nghĩa** vật tư đã được trả vật lý từ dây chuyền về kho: phải xác nhận hàng thực tế, batch và vị trí nhận. Nếu cần trả một phần, kiểm tra giao dịch xử lý quantity và nguyên tắc truy vết của hệ thống, không giả định chức năng Cancellation luôn hỗ trợ mọi kiểu partial cancellation.

### 6.2. Khác biệt so với “đảo số lượng”

| Phép kiểm tra | Đúng | Nguy cơ sai |
|---|---|---|
| Chứng từ gốc | Hủy đúng 261 đã post, dùng document reference | Ghi một 262 “tự do” không nối được với chứng từ sai. |
| Đơn vị số lượng | So **base UoM** và entry UoM, có chuyển đổi đúng | 1 hộp bị hiểu thành 1 EA. |
| Plant/Storage Location | Cùng inventory segment theo chứng từ gốc hoặc luồng được phê duyệt | Hoàn vào kho khác chỉ để cân số lượng. |
| Batch/Serial | Theo đúng batch/serial của hàng trả | Hoàn sai lô dù tổng lượng tăng đúng. |
| CO assignment | Production order đúng | Lệnh A được hoàn hàng nhưng lệnh B giữ nguyên chi phí. |
| Kỳ và valuation | Có ngày post và accounting document phù hợp | Chứng từ lượng đã đảo nhưng giá trị chưa đối chiếu được. |

**Lưu ý:** Nếu 261 vốn được tạo khi confirmation và hệ thống hỗ trợ hủy liên kết, cần xử lý thông qua **CO13/CORS** trước. SAP lưu ý rằng thao tác hủy rời material document của goods movement tạo bởi confirmation có thể không được hỗ trợ hoặc gây chênh lệch trạng thái giữa PP và MM.

## 7. Đảo nhập thành phẩm 101 thành 102

### 7.1. Quy trình đối với receipt ghi riêng

Khi thành phẩm được nhập kho **độc lập** bằng **MIGO – Goods Receipt for Order** (101), không liên kết với cơ chế tự động goods receipt của confirmation, thực hiện:

1. Tìm material document 101 và kiểm tra **số lệnh, material FG, batch, plant/storage location, stock type, quantity, UoM**.
2. Xác nhận kho còn đủ lượng thành phẩm cần đảo, đúng phân loại tồn. Nếu đã có picking, delivery, xuất bán, chuyển kho, inspection lot, HU, serial hoặc EWM warehouse task, giải quyết phụ thuộc trước theo đúng nghiệp vụ.
3. Dùng **MIGO – Cancellation** với **material document gốc và fiscal year**; kiểm tra hệ thống đề xuất reversal type **102**.
4. Kiểm tra quantity, date, movement type và mô tả lý do trước khi post.
5. Ghi material document 102 và accounting document liên quan. Đối chiếu số lượng **goods received to order** và tồn FG sau đảo trong **CO03** và báo cáo tồn kho.
6. Hậu kiểm FI/CO để bảo đảm giá trị stock/credit to order không còn sai lệch với thực tế.

**102** thường giảm tồn kho thành phẩm đã nhập từ lệnh. Tuy nhiên, nếu 101 tự sinh khi xác nhận công đoạn cuối, **CO13** có thể thực hiện/khởi tạo đảo receipt liên kết; không thực hiện thêm MIGO nếu reversal đã có.

### 7.2. Tình huống đã bán hoặc tiêu thụ thành phẩm

Giả sử ban đầu nhập 8 EA nhưng chỉ còn 3 EA trong kho khả dụng. Hủy 101 toàn bộ 8 EA có thể bị từ chối do không đủ stock ở kho/batch tương ứng. Cần truy tìm 5 EA thiếu đã đi đâu, tổ chức nghiệp vụ hoàn trả hoặc reversal chứng từ phát sinh về sau, và giải quyết nghĩa vụ logistics/kế toán liên quan. Không chuyển stock từ batch khác để hủy cho “đủ số” nếu không có giao dịch thực và sự phê duyệt tương ứng.

## 8. Thứ tự xử lý an toàn theo nguồn gốc giao dịch

```mermaid
flowchart TD
    A["Có yêu cầu hủy sản xuất?"] --> B{"261/101 gắn trực tiếp với confirmation?"}
    B -->|"Có"| C["Đối chiếu CO14, stock, period, downstream"]
    C --> D["CO13/CORS hủy đúng confirmation"]
    D --> E["Kiểm tra reversal material documents + COGI/CO1P"]
    B -->|"Không: MM-IM độc lập"| F["Đối chiếu material document, order và chứng từ downstream"]
    F --> G["Hủy material document gốc bằng nghiệp vụ MM phù hợp"]
    E --> H{"Còn chứng từ độc lập hoặc lỗi post?"}
    H -->|"Có"| I["Xử lý riêng đúng document/error, không tạo đảo trùng"]
    H -->|"Không"| J["Đối chiếu tồn, confirmation, FI/CO"]
    G --> J
    I --> J
```

Trình tự chi tiết tùy cách tích hợp và tình trạng kho, nhưng các nguyên tắc sau luôn đúng:

- **Đảo nghiệp vụ downstream trước khi đảo nguồn** khi cần đưa tồn thực trở về vị trí hợp lệ, chẳng hạn đã giao hàng hay chuyển kho sau receipt.
- Nếu goods movements là **tự động và liên kết**, dùng **hủy confirmation** làm điểm xuất phát và để hệ thống đề xuất đảo; sau đó kiểm tra chứng từ thực post.
- Nếu toàn bộ goods movements **ghi độc lập**, thường cần **đảo receipt 101 trước** để loại nhập thành phẩm sai, rồi xử lý 261 độc lập, đồng thời hủy confirmation (nếu có) theo trình tự được bộ phận PP/MM/CO xác nhận. Không dùng “thứ tự cứng” khi có EWM/QM hoặc posting queue.
- Sau mỗi bước, ghi lại số chứng từ mới và số lượng thực đã đảo. Không chạy lại giao dịch chỉ vì người dùng chưa thấy số lượng thay đổi trên một báo cáo chưa refresh.

## 9. Ví dụ xuyên PP – MM – FI/CO

### 9.1. Dữ kiện tình huống

Doanh nghiệp sản xuất thành phẩm **FG-100** từ nguyên liệu **RM-010** tại nhà máy **P100**:

| Dữ liệu | Giá trị giả định |
|---|---|
| Production order | `10000729`, đã release, kế hoạch 10 EA FG-100. |
| Confirmation | Counter `001` tại operation `0010`, yield **8 EA**, scrap 0; ghi nhận 8 giờ máy. |
| BOM | 1 EA FG-100 cần **3 EA RM-010**. |
| Xuất vật tư | 261, **24 EA RM-010**, backflush từ storage location `RM01`. |
| Nhập thành phẩm | 101, **8 EA FG-100**, auto GR vào storage location `FG01`. |
| Tồn RM-010 trước confirmation | 100 EA tại `RM01`. |
| Tồn FG-100 trước confirmation | 5 EA tại `FG01`. |
| Đơn giá RM minh họa | 50.000 VND/EA. |
| Giá chuẩn FG minh họa | 200.000 VND/EA. |
| Activity minh họa | 8 giờ × 50.000 VND/giờ = 400.000 VND (giả định đã được xác nhận vào CO). |

**Giả định bắt buộc:** không có các movements khác, không lỗi COGI, không chuyển stock type, không trả vật tư hay xuất bán thành phẩm; giá và số lượng được giữ cố định trong khoảng thử; movement reversal có thể post hợp lệ trong kỳ đang mở. Đây là ca số học độc lập phục vụ thực hành, không phải dự báo bút toán FI thực tế ở mọi tenant.

### 9.2. Chuỗi biến động

| Mốc | Confirmation net | RM-010 tại RM01 | FG-100 tại FG01 | Diễn giải |
|---|---:|---:|---:|---|
| Trước xác nhận | 0 EA | **100 EA** | **5 EA** | Tồn ban đầu. |
| Sau CO11N/CO15 | +8 EA | **76 EA** | **13 EA** | Backflush 261: −24 RM; auto GR 101: +8 FG. |
| Sau CO13 và post đủ đảo | **0 EA** | **100 EA** | **5 EA** | 262: +24 RM; 102: −8 FG; confirmation bị hủy. |

Minh họa các cặp chứng từ gốc–đảo (**số chứng từ chỉ là ví dụ**):

| Giao dịch gốc | Số lượng | Giao dịch đảo kỳ vọng | Số lượng | Liên kết kiểm tra |
|---|---:|---|---:|---|
| Confirmation counter `001` | +8 EA yield, +8 giờ activity | Cancellation của counter `001` | −8 EA yield, đảo activity liên quan | CO14 cho confirmation group/counter. |
| Material doc `500001201` /2027, 261 | −24 EA RM-010 | Material doc `500001203` /2027, 262 | +24 EA RM-010 | Chứng từ đảo tham chiếu material document gốc, cùng order. |
| Material doc `500001202` /2027, 101 | +8 EA FG-100 | Material doc `500001204` /2027, 102 | −8 EA FG-100 | Chứng từ đảo tham chiếu 101 và đúng batch/location. |

**Kiểm tra số lượng:**

```text
Tiêu hao RM theo BOM     = 8 FG × 3 RM/FG = 24 EA RM
RM sau xác nhận          = 100 - 24 = 76 EA
FG sau xác nhận          =   5 +  8 = 13 EA

RM sau hủy confirmation  =  76 + 24 = 100 EA
FG sau hủy confirmation  =  13 -  8 =   5 EA
Yield ròng sau hủy       =   8 -  8 =   0 EA
```

**Kiểm tra giá trị minh họa:** 261 làm giảm giá trị tồn RM **24 × 50.000 = 1.200.000 VND**; 101 tăng giá trị tồn FG **8 × 200.000 = 1.600.000 VND**. Nếu đã ghi nhận activity 8 giờ × 50.000 VND = **400.000 VND**, chi phí thực tế được đưa vào lệnh có thể minh họa bằng **1.600.000 VND** trước khi tính chênh lệch/settlement. Khi đảo toàn bộ ba thành phần phù hợp, các ảnh hưởng ròng tương ứng phải về **0** trong phạm vi tình huống.

Giá trị trên chỉ là **mô hình kiểm soát**: actual posting phụ thuộc price control, valuation, cost component, activity type, account determination, material ledger, kỳ kế toán và cấu hình CO. Không suy ra một cặp tài khoản GL cố định từ movement type khi chưa xem accounting document.

### 9.3. Bút toán nghiệp vụ định hướng

| Sự kiện | Tác động MM/FI điển hình | Tác động CO điển hình |
|---|---|---|
| 261 xuất nguyên liệu | **Có** giảm tài sản tồn kho nguyên liệu; đối ứng tài khoản tiêu hao/stock change theo cấu hình | **Có** chi phí vật tư vào production order. |
| 262 hoàn xuất | Ghi ngược ảnh hưởng của 261 | Giảm/đảo chi phí vật tư trên order. |
| 101 nhập thành phẩm | **Có** tăng giá trị tồn thành phẩm, đối ứng theo tài khoản ghi nhận sản xuất | Credit/giảm chi phí phải gánh trên order theo phương pháp định giá. |
| 102 hoàn nhập | Ghi ngược ảnh hưởng của 101 | Đảo credit liên quan tới receipt. |
| Xác nhận thời gian/hoạt động | Có thể không phát sinh cùng loại material document | Phân bổ hoạt động nội bộ từ cost center sang order; khi hủy đúng confirmation, phải kiểm tra ảnh hưởng đảo CO. |

Lưu ý: giá trị **1.600.000 VND** từ GR và tổng **1.600.000 VND** chi phí nguyên liệu + activity bằng nhau chỉ vì giả định của ví dụ. Thực tế có thể xuất hiện **WIP, variance, revaluation, settlement**; ngay cả khi số lượng đã về đúng, FI/CO có thể còn phải xử lý nghiệp vụ tháng hoặc tài liệu phát sinh sau đó.

## 10. Bài thực hành và tự kiểm chứng

### 10.1. Đề bài thao tác

Trong hệ thống thử nghiệm, dựng hoặc chọn một production order có BOM **3 RM-010/1 FG-100**, plant `P100`, storage locations `RM01/FG01`, confirmation **8 EA**, backflush 261 **24 EA RM-010** và auto GR 101 **8 EA FG-100**. Tồn ban đầu đủ để xử lý và không có giao dịch downstream. Người học cần:

1. Xác nhận số lượng sau khi confirmation và ghi bộ chứng từ gốc.
2. Xác định CO13 nào cần hủy và chuẩn bị thông tin confirmation **number/counter**.
3. Hủy confirmation, ghi document/counter bị canceled; xác nhận material documents đảo thực tế.
4. Đối chiếu RM và FG còn lại, chi phí vật tư/activity, order status và posting date.
5. Lập bảng đối chiếu riêng cho **phương án B**: thay hai movements auto bằng một 261 và một 101 **độc lập**. Chỉ ra bước MM cancellation phải làm thêm sau CO13 và chứng từ nào không được đảo hai lần.

**Không thực hành ghi/hủy trên tenant sản xuất thật** nếu không thuộc quy trình thay đổi được cho phép. Có thể thực hiện bài tập lý thuyết bằng bảng chứng từ nếu không có quyền post.

### 10.2. Tự đối chiếu kết quả

- **Đáp án số lượng:** RM-010 từ **100 → 76 → 100 EA**; FG-100 từ **5 → 13 → 5 EA**; yield ròng từ **0 → 8 → 0 EA**.
- **Đáp án kế toán minh họa:** 261 và 262 có ảnh hưởng ròng bằng **0** đối với RM (1.200.000 VND); 101 và 102 có ảnh hưởng ròng bằng **0** đối với FG (1.600.000 VND); activity gắn với confirmation có ảnh hưởng ròng **0** nếu đảo thành công theo cùng đối tượng và phạm vi.
- **Đáp án phương án B:** hủy confirmation bằng CO13 **không đủ bằng chứng** rằng 261/101 độc lập được đảo; phải hủy đúng material documents độc lập theo MM, đọc kết quả, và không tạo thêm reversal nếu đã phát sinh. Nếu hệ thống không chấp nhận hủy 101 vì thiếu tồn, cần xử lý chứng từ downstream để đưa hàng về trước.
- **Điều kiện đạt:** confirmation hủy đúng counter, không còn movement error/chờ xử lý, số lượng và giá trị đối chiếu được theo chứng từ gốc–đảo. Nếu có sai lệch, phải ghi **nguyên nhân và chứng từ tồn đọng**; không đánh dấu PASS chỉ vì màn hình CO13 báo thành công.

### 10.3. Mẫu bảng bằng chứng

| Kiểm tra | Trước hủy | Sau hủy | Chứng từ/bằng chứng |
|---|---|---|---|
| Confirmation yield/counter | 8 EA / `001` | Canceled, yield ròng 0 EA | CO14, CO03. |
| RM-010 stock | 76 EA | 100 EA | 261, 262, báo cáo tồn. |
| FG-100 stock | 13 EA | 5 EA | 101, 102, báo cáo tồn. |
| Giá trị RM | −1.200.000 VND | 0 VND ròng | Accounting docs của 261/262. |
| Giá trị FG | +1.600.000 VND | 0 VND ròng | Accounting docs của 101/102. |
| CO order actuals | Có material/activity/GR credit | Không còn ảnh hưởng của bộ chứng từ giả định | Báo cáo actual cost theo order. |
| COGI / CO1P | Không có lỗi/chờ trong ca giả định | Không còn error record chưa giải quyết | Trạng thái postprocessing. |

## 11. Khắc phục lỗi và các tình huống đặc biệt

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| CO13 không thấy confirmation cần hủy | Sai order/operation/counter, đã hủy trước hoặc thiếu quyền | Mở CO14, kiểm tra đúng group/counter, status và authorizations. |
| CO13 hoàn tất nhưng không có 262 | 261 độc lập; 261 không thuộc confirmation đã hủy; goods movement lỗi; 261 gắn operation khác | Truy vết document origin, goods movement details, COGI/CO1P; xử lý riêng khi thực sự độc lập. |
| CO13 hủy 101 nhưng còn 261 | Backflush gắn operation khác, lỗi posting, người dùng thay đổi danh sách goods movements hoặc 261 độc lập | So từng document item và confirmation counter; không cộng số liệu theo cả order mà bỏ qua operation. |
| 102 bị từ chối vì thiếu tồn FG | FG đã bị xuất, chuyển kho, ở batch/stock type khác, nằm trong HU/QM/EWM | Truy document flow, thực hiện nghiệp vụ upstream/downstream đúng trước khi retry. |
| “Posting period is closed” | Kỳ MM/FI không cho phép ngày post | Phối hợp kế toán chọn kỳ/ngày đảo hợp lệ; theo chính sách doanh nghiệp. |
| 262 không khớp stock/batch | Mã lô, location, special stock hoặc serial không đồng nhất | Đối chiếu chứng từ gốc và hàng hoàn thực tế; sửa mapping/quan hệ quản lý kho. |
| Confirmation canceled nhưng stock không khớp | Error queue còn records; auto movement chưa chạy; có posting độc lập | Kiểm tra COGI, CO1P, job log và đối ứng material document thực tế. |
| Lượng đã đúng nhưng actual cost order vẫn lệch | Activity/overhead, variance, settlement, giá trị tồn, kỳ khác hoặc FI posting tồn đọng | So accounting document theo movement với CO actual, settlement và posting dates. |
| Lệnh đã TECO/CLSD | Status chặn xác nhận/hủy hoặc nghiệp vụ kế tiếp | Kiểm tra trạng thái và quy trình mở lại theo quyền được cấp; tránh thay status chỉ để vượt kiểm soát. |
| Dòng 101/261 liên quan EWM | Delivery/warehouse tasks, consumption posting delivery, GR EWM chưa reverse | Theo luồng ERP–EWM có tích hợp; phối hợp kho để đảo tại hệ thống chủ quản. |
| Đã hủy lần trước nhưng người dùng chạy lại | Báo cáo chưa refresh hoặc confirmation counter khác | Tra material document references và confirmation status trước mọi lần post. |

### 11.1. COGI và CO1P

- **COGI** xử lý error records của **automatic goods movements** trong bối cảnh confirmation. Một confirmation có thể lưu thành công nhưng goods movement thất bại do thiếu stock, storage location, batch, posting period…; không được chỉ dựa vào success của confirmation để kết luận đã hoàn tất kho.
- **CO1P** xử lý các bản ghi confirmation/goods movements được lên lịch xử lý tiếp (*future change records*) trong những cấu hình chạy deferred/background. Một reversal có thể chưa hiện trong tài liệu kho cho tới khi luồng tiếp xử lý hoàn thành.
- Khi cần hủy và có error record tồn tại, xác minh record đó là **giao dịch gốc** hay **giao dịch đảo**, đã post hay chưa. **Không xóa error record để xóa dấu vết** và cũng không post thủ công cùng chuyển động để “bù” khi chưa xác định rõ việc xử lý tự động.
- Nếu hóa đơn/đơn hàng, tồn kho hoặc FI/CO đã có chuyển động phát sinh sau, sự khác biệt giữa hệ thống nguồn và đích phải được ghi trong nhật ký đối chiếu.

### 11.2. QM và EWM

Với **QM**, goods receipt có thể đưa hàng vào quality inspection stock và tạo inspection lot. Khi đó, việc đảo phải tôn trọng trạng thái lô kiểm định, usage decision và stock type; không giả định 102 có thể trừ trực tiếp unrestricted stock.

Với **EWM**, một số quy trình confirmation sinh **delivery** cho việc nhận hàng và thực hiện goods movement ở EWM. Tài liệu SAP về tích hợp sản xuất/EWM mô tả trường hợp hủy confirmation từ ERP rồi cần **reverse goods receipt tại EWM** (ví dụ thông qua inbound delivery processing), đồng thời đảo GI nguyên vật liệu theo quy trình tích hợp. Vì vậy, đường đi chuẩn không nhất thiết là CO13 rồi MIGO; phải xác nhận trước doanh nghiệp đang chạy warehouse integration nào.

### 11.3. Ảnh hưởng đến trạng thái lệnh

Sau khi hủy partial/final confirmation và reversal, trạng thái **PCNF/CNF, PDLV/DLV**, số lượng received/withdrawn, open quantities và remaining work có thể thay đổi tùy tổng các confirmations và receipts còn lại. Một lệnh từng có status CNF không nhất thiết mất toàn bộ tiến độ nếu chỉ hủy **một counter** trong nhiều lần xác nhận. Các trạng thái **TECO/CLSD** cần nghiệp vụ quản lý lệnh riêng; không giả định CO13 tự bỏ chúng.

## 12. Quy trình đối chiếu cuối cùng và tiêu chí chấp nhận

Để kết luận một yêu cầu reversal đã xử lý đúng, sử dụng bảng đối chiếu theo từng **order–material–plant–location–batch–posting period**:

| Lớp đối chiếu | Câu hỏi kiểm soát | Tiêu chí PASS |
|---|---|---|
| **PP confirmation** | Đã hủy đúng group/counter và operation? Yield/scrap/activity ròng còn bao nhiêu? | Có dấu vết hủy, số lượng/activities đúng với thực tế sau điều chỉnh. |
| **MM goods issue** | 261 gốc được bù bằng 262 nào? Quantity, UoM, location, batch đã khớp? | Không còn chênh lệch vật tư không được giải thích. |
| **MM goods receipt** | 101 gốc được bù bằng 102 nào? Đã loại quantity nhập sai khỏi đúng stock segment? | Không còn chênh lệch FG không được giải thích. |
| **FI** | Material documents có accounting docs? Tác động tài khoản và kỳ hạch toán thế nào? | Giá trị tài sản/tài khoản đối ứng có thể truy vết; chênh lệch do giá/kỳ được giải thích. |
| **CO** | Material consumption, activity allocation, GR credit, WIP/variance/settlement còn gì? | Chỉ còn chi phí hợp lệ của thực tế sản xuất; các phần còn lại có chứng từ giải trình. |
| **Integration** | COGI/CO1P/EWM/QM có bản ghi đang chờ, lỗi hoặc giao dịch bị kẹt? | Không còn outstanding transaction trong phạm vi đảo, hoặc có owner/phương án xử lý rõ ràng. |
| **Audit trail** | Có đủ người thao tác, ngày, lý do, chứng từ gốc và đảo? | Có thể tái dựng chuỗi nghiệp vụ mà không cần suy đoán. |

Nếu các cặp 261/262 và 101/102 đã có đủ nhưng confirmation chưa canceled, hoặc ngược lại, **chưa đạt**: phải kiểm tra đồng thời PP, MM và FI/CO. Nếu lượng đúng mà giá trị không đúng, cần tiếp tục kiểm chứng valuation, giá chuẩn/giá di động, hoạt động, variances hoặc kỳ hạch toán; không ghi tăng/giảm inventory mới để che lệch số liệu tài chính.

## 13. Câu hỏi ôn tập

1. Một production order có hai lần xác nhận tại operation 0010. Vì sao không được hủy theo order mà bỏ qua confirmation counter?
2. Khi CO13 đã sinh 262 từ backflush, điều gì xảy ra nếu tiếp tục MIGO hủy lại cùng 261?
3. Nếu 101 được nhập độc lập từ kho sau confirmation, vì sao CO13 có thể không tạo 102 cho material document này?
4. Sau khi hủy, lượng FG tồn đã trở về ban đầu nhưng chi phí lệnh vẫn dương. Nên kiểm tra những nghiệp vụ nào?
5. Tại sao trường hợp có EWM hoặc QM không thể áp dụng máy móc trình tự CO13 → MIGO 102 → MIGO 262?

**Gợi ý:** (1) mỗi counter có yield/activity và linked goods movements riêng; (2) có nguy cơ hoàn hai lần hoặc tạo sai lệch, hệ thống cũng có thể ngăn; (3) nguồn gốc MM độc lập; (4) CO activities, overhead, accounting docs, giá, settlement và kỳ; (5) stock/delivery/inspection và quyền chủ quản nghiệp vụ có thể thuộc luồng khác.

## 14. Tài liệu SAP tham khảo

Các tài liệu dưới đây được dùng để kiểm chứng nguyên tắc thao tác. Khi áp dụng vào tenant, đối chiếu **phiên bản SAP S/4HANA/ECC, process order vs production order, delivery/EWM, user authorization và customizing** của doanh nghiệp.

- [SAP Help — Canceling Confirmations (Production Orders, SAP ERP)](https://help.sap.com/docs/PRODUCT_ID/bfece09273bd474d82fdd97bae070c25/4004b753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.28): chọn confirmation theo order/operation hoặc confirmation/counter, lưu lý do hủy; muốn tái lập phải tạo confirmation mới.
- [SAP Help — Cancel Confirmation (Production Order Confirmation API, SAP S/4HANA)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6f0333202384ba2b48a841a4a6deb1b/5cdf2067f4a2498d953d9e7a1242f291.html?locale=en-US): goods movements gắn với confirmation được đảo theo API, xử lý các counter theo thứ tự phù hợp.
- [SAP Help — Supported Movement Types](https://help.sap.com/docs/IRPA_S4HANA/18862e3cddb74ce7ac751f49e568c1e0/a99a1bcb969f4939957469ea7d251e78.html): ví dụ các cặp 101/102, 261/262, 531/532 trong Inventory Management.
- [SAP Help — Create Confirmation on Order Level](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6f0333202384ba2b48a841a4a6deb1b/6c55f418450f461892a87ef1677387b6.html?locale=en-US&state=PRODUCTION&version=2025.002): trường hợp confirmation đã được lưu nhưng goods movements lỗi cần xử lý bằng COGI.
- [SAP Help — Automatic Goods Receipt in Order Combination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/34de0103497c4b80a7c7fbf6952ff971/63dffa0965de4de1971bb8d13a4576ea.html): minh họa vai trò của COGI/CO1P khi tự động GR và hủy confirmation.
- [SAP Help — Cancellation of Consumption Posting Delivery (SAP EWM)](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/57574d15fa1d414792d74047b66c3e41/fcf0d5762cf944d79d3bdf6cd937bef1.html?locale=en-US): ví dụ luồng hủy consumption posting/delivery và reverse GR trong EWM.
