# Lập bảng giá trị cấu hình trước và sau thay đổi để truy nguyên một kết quả hạch toán sai

## 1. Vì sao phải so sánh cấu hình trước và sau?

Một chứng từ ERP có thể được tạo đúng theo thao tác người dùng nhưng vẫn sinh bút toán sai vì hệ thống đang áp dụng một giá trị cấu hình không phù hợp. Ví dụ, cùng một phiếu nhập kho, cùng mã vật tư và cùng pháp nhân, nhưng tài khoản ghi Nợ thay đổi sau khi bảng xác định tài khoản được cập nhật. Nếu chỉ nhìn chứng từ hiện tại hoặc cấu hình hiện tại, nhóm dự án khó biết lỗi bắt đầu từ khi nào, thay đổi nào gây ra và những giao dịch nào đã bị ảnh hưởng.

**Bảng giá trị cấu hình trước và sau (before/after configuration comparison)** ghi lại có cấu trúc các tham số có liên quan, giá trị trước thay đổi, giá trị sau thay đổi, phạm vi áp dụng, thời điểm và bằng chứng của thay đổi. Khi kết hợp với chứng từ hạch toán, log thay đổi và điều kiện nghiệp vụ, bảng này giúp truy nguyên vì sao một sự kiện đã tạo ra kết quả kế toán cụ thể.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — việc so sánh cấu hình cần được thực hiện có kiểm soát trong khảo sát fit-gap, thiết kế blueprint, cấu hình, SIT/UAT, cutover và hỗ trợ sau go-live.

Mục tiêu của bài là giúp người học:

1. Thu thập đúng bộ giá trị cấu hình có thể quyết định kết quả hạch toán.
2. Ghi được trạng thái trước/sau với phiên bản, phạm vi, thời điểm, nguồn và người phê duyệt.
3. Lần theo chuỗi điều kiện từ giao dịch tới quy tắc xác định tài khoản.
4. Phân biệt lỗi cấu hình với lỗi dữ liệu chủ, giao dịch, tích hợp hoặc xử lý tùy chỉnh.
5. Chứng minh quan hệ nhân quả bằng tái hiện có kiểm soát và đối chiếu chứng từ.
6. Xác định phạm vi giao dịch bị ảnh hưởng, đề xuất sửa chữa và thiết kế kiểm thử hồi quy.

## 2. Phân biệt cấu hình, dữ liệu chủ và dữ liệu giao dịch

Khi điều tra một bút toán sai, cần phân biệt ba lớp. Nếu gộp chúng thành “tham số ERP”, nhóm xử lý có thể sửa nhầm lớp và làm phát sinh lỗi mới.

| Lớp | Ý nghĩa | Ví dụ | Cách kiểm chứng |
|---|---|---|---|
| **Configuration** | Quy tắc hoặc tham số quyết định cách hệ thống xử lý | Ánh xạ transaction key sang tài khoản GL; rule định giá; loại chứng từ | Export cấu hình, lịch sử thay đổi, transport/change log |
| **Master data** | Dữ liệu nền của đối tượng nghiệp vụ | Valuation class của vật tư, nhóm khách hàng, tài khoản nhà cung cấp, plant | Lịch sử thay đổi master, bản ghi có hiệu lực, người duyệt |
| **Transaction data** | Dữ liệu của sự kiện đã phát sinh | Phiếu nhập, hóa đơn, dòng xuất kho, journal, ngày hạch toán | Chứng từ gốc, document flow, log tích hợp, accounting document |

Ví dụ, hệ thống ghi nhận vật tư vào tài khoản chi phí thay vì tài khoản tồn kho. Nguyên nhân có thể là:

- Bảng cấu hình xác định tài khoản bị đổi.
- Valuation class trên mã vật tư bị sửa.
- Vật tư được tạo bằng loại vật tư hoặc plant khác.
- Phiếu nhập dùng movement type hoặc account assignment khác.
- Interface gửi sai mã pháp nhân, loại giao dịch hoặc tài khoản.
- Bút toán bị thay đổi bởi substitution, validation, extension hoặc quy tắc tùy chỉnh.

Do đó, **thấy giá trị cấu hình khác nhau chưa đủ chứng minh nó gây lỗi**. Cần xác định hệ thống thực sự đã đọc giá trị nào tại thời điểm post, giao dịch có thỏa điều kiện áp dụng không và kết quả có thay đổi khi chỉ thay đúng tham số đó trong môi trường thử nghiệm hay không.

## 3. Chốt phạm vi điều tra trước khi lấy cấu hình

Trước khi export, cần khóa phạm vi để tránh so sánh quá rộng hoặc bỏ sót chiều điều kiện.

### 3.1. Xác định chứng từ sai

Thu thập tối thiểu:

- Mã chứng từ nghiệp vụ và mã chứng từ kế toán.
- Pháp nhân, sổ kế toán, plant/kho và phân hệ.
- Loại giao dịch, movement type hoặc transaction event.
- Mã vật tư/đối tượng, loại vật tư, valuation class hoặc nhóm định khoản.
- Ngày sự kiện, document date, posting date và múi giờ.
- Số lượng, đơn vị tính, giá trị, đồng tiền và tỷ giá.
- Tài khoản mong đợi, tài khoản thực tế, số tiền Nợ/Có.
- Người tạo, nguồn giao dịch (UI/API/batch) và trạng thái post.

### 3.2. Xác định ranh giới thời gian

Không chỉ hỏi “cấu hình hiện tại là gì?”. Cần xác định:

1. Giao dịch sai được post lúc nào?
2. Thay đổi cấu hình được tạo, phê duyệt, chuyển môi trường và kích hoạt lúc nào?
3. Có nhiều lần thay đổi trong khoảng thời gian điều tra không?
4. Có giao dịch được tạo trước nhưng post sau thay đổi không?
5. Có batch hoặc interface chạy trễ, sử dụng dữ liệu đã xếp hàng từ trước không?
6. Có khác biệt múi giờ hoặc ngày hiệu lực khiến mốc hiển thị khác mốc thực thi?

Nếu ERP không lưu lịch sử giá trị theo thời gian, cần kết hợp snapshot cấu hình, transport log, change ticket, audit log, backup hoặc bản export có kiểm soát. Không tự suy ra ngày hiệu lực từ ngày tạo ticket nếu chưa chứng minh thay đổi đã được import và áp dụng.

### 3.3. Xác định môi trường và phiên bản

| Thuộc tính | Cần ghi |
|---|---|
| Environment | DEV, TEST/QAS, PRE-PROD hoặc PROD |
| Tenant/client | Phạm vi cấu hình và dữ liệu đang kiểm tra |
| ERP release/build | Phiên bản phần mềm và patch liên quan |
| Configuration baseline | Mã snapshot hoặc version cấu hình |
| Transport/change package | Mã gói chuyển cấu hình, ngày import và trạng thái |
| Extracted at | Ngày giờ export, múi giờ và người thực hiện |
| Source/evidence | Báo cáo export, audit log, repository hoặc ticket |

Không so một snapshot DEV với PROD rồi kết luận khác biệt đó là thay đổi gây lỗi. Hai môi trường có thể được cấu hình khác nhau có chủ đích. Phải xác định baseline đã được phê duyệt cho môi trường đang phát sinh chứng từ.

## 4. Chuỗi xác định tài khoản cần lần theo

Trong nhiều ERP, tài khoản GL không được chọn trực tiếp chỉ từ mã vật tư. Hệ thống có thể kết hợp pháp nhân, chart of accounts, valuation area/grouping, loại giao dịch, movement type, valuation class, account modifier, loại chứng từ, tài khoản đối ứng và các quy tắc bổ sung.

Một chuỗi khái niệm để điều tra có thể là:

1. **Pháp nhân / company code:** xác định sổ và chart of accounts áp dụng.
2. **Plant / valuation area:** xác định phạm vi định giá tồn kho.
3. **Loại vật tư / valuation class:** xác định nhóm định khoản của vật tư.
4. **Business event / movement type:** xác định loại nghiệp vụ, ví dụ nhập mua, xuất dùng, điều chuyển hoặc điều chỉnh.
5. **Transaction key / account modifier:** phân biệt mục đích ghi Nợ/Có và loại giao dịch.
6. **Account determination rule:** tìm tài khoản GL tương ứng với tổ hợp điều kiện.
7. **Substitution/validation/extension:** kiểm tra quy tắc bổ sung có ghi đè hoặc thay đổi kết quả không.
8. **Posting document:** xác nhận tài khoản cuối cùng và giá trị thực tế đã ghi sổ.

~~~mermaid
flowchart TD
    A[Chứng từ nghiệp vụ] --> B[Pháp nhân / sổ / plant]
    B --> C[Loại giao dịch và movement type]
    C --> D[Master data: vật tư / valuation class]
    D --> E[Transaction key / account modifier]
    E --> F[Bảng xác định tài khoản]
    F --> G[Substitution / validation / extension]
    G --> H[Bút toán kế toán thực tế]
    H --> I[Đối chiếu tài khoản mong đợi và tài khoản đã post]
~~~

Đây là sơ đồ logic tổng quát. Tên trường, thứ tự xác định và khả năng lưu lịch sử khác nhau theo sản phẩm ERP và phiên bản. Khi triển khai thật, dùng tài liệu cấu hình và kết quả debug/trace của chính hệ thống, không mặc định đường dẫn cấu hình của một nhà cung cấp áp dụng cho nhà cung cấp khác.

## 5. Cấu trúc bảng before/after

Một bảng tốt phải cho người khác tái lập được kết luận mà không cần hỏi người điều tra đã “nhìn ở màn hình nào”.

### 5.1. Trường thông tin bắt buộc

| Trường | Ý nghĩa |
|---|---|
| Comparison ID | Mã bộ so sánh, ví dụ CFG-CMP-001 |
| Config item ID/path | Mã hoặc đường dẫn tham số trong ERP |
| Description | Ý nghĩa nghiệp vụ của tham số |
| Scope dimensions | Pháp nhân, plant, valuation area, chart, module, transaction key… |
| Value before | Giá trị trước thay đổi |
| Value after | Giá trị sau thay đổi |
| Data type/unit | Kiểu dữ liệu, đơn vị, tiền tệ hoặc định dạng |
| Effective/deployment time | Thời điểm thay đổi được áp dụng thực tế |
| Change ID / transport | Mã yêu cầu thay đổi và gói triển khai |
| Changed by / approved by | Người thay đổi và người phê duyệt |
| Source evidence | Snapshot, log, export, ticket, checksum hoặc tài liệu nguồn |
| Environment/version | Môi trường, tenant/client và release |
| Impacted process | Quy trình và giao dịch có thể bị ảnh hưởng |
| Verification status | Chưa xác minh, xác minh một phần, đã tái hiện, đã loại trừ |

### 5.2. Mẫu bảng so sánh

| Config item | Scope | Trước thay đổi | Sau thay đổi | Nguồn / Change ID | Nhận định ban đầu |
|---|---|---|---|---|---|
| Account determination / BSX | VN01, chart COA1, valuation group 0001 | INV-RAW-01 | EXP-MFG-01 | CFG-BASE-2026-11 / CHG-FI-042 | Có khả năng đổi tài khoản tồn kho sang chi phí |
| Account determination / WRX | VN01, chart COA1, valuation group 0001 | GRIR-TRADE-01 | GRIR-TRADE-01 | Cùng snapshot | Không thấy thay đổi ở dòng đối ứng |
| Valuation class | Vật tư MAT-PKG-01 | 3000 | 3000 | Master snapshot | Không đổi trong ví dụ |
| Movement type | Nhập mua 101 | 101 | 101 | Transaction document | Không đổi |
| Posting date rule | VN01 / Inventory | Theo kỳ mở | Theo kỳ mở | Calendar baseline | Cần xác nhận riêng nếu kỳ có thay đổi |

Các mã tài khoản và mã tham số trong bài là **dữ liệu giả định để học cách điều tra**, không phải chart of accounts hay đường dẫn cấu hình chuẩn của một sản phẩm ERP. Nhận định trong cột cuối chỉ là giả thuyết cho tới khi có kết quả trace và tái hiện.

### 5.3. Ghi cả thay đổi không đổi

Chỉ liệt kê tham số khác nhau có thể làm mất bối cảnh. Nên lưu hai lớp:

- **Full snapshot:** toàn bộ nhóm cấu hình liên quan trước và sau, cùng điều kiện lọc.
- **Delta table:** chỉ các dòng khác nhau, nhưng giữ đường dẫn và khóa phạm vi để đối chiếu với snapshot.

Ví dụ, nếu tài khoản BSX thay đổi nhưng WRX, valuation class và movement type giữ nguyên, ghi rõ chúng không đổi giúp thu hẹp giả thuyết. Không được kết luận “không thay đổi” nếu trường đó chưa được export hoặc chưa có bằng chứng.

## 6. Ví dụ điều tra: phiếu nhập kho ghi vào tài khoản chi phí

### 6.1. Bối cảnh giả định

Công ty **VN01** sử dụng ERP cho mua hàng và tồn kho. Vật tư **MAT-PKG-01** là vật liệu bao bì, được quản lý theo valuation class **3000**. Khi nhận hàng từ nhà cung cấp, nghiệp vụ nhập mua dùng movement type **101**. Theo blueprint đã duyệt, giá trị hàng nhận phải được ghi vào tài khoản tồn kho **INV-RAW-01**; tài khoản đối ứng hàng nhận chưa có hóa đơn là **GRIR-TRADE-01**.

Ngày 01/12/2026, một thay đổi cấu hình có mã **CHG-FI-042** được đưa vào PROD. Sau thay đổi, một số phiếu nhập đã ghi Nợ vào tài khoản chi phí **EXP-MFG-01** thay vì tài khoản tồn kho. Các mã, ngày và số tiền trong tình huống đều là giả định.

### 6.2. Chứng từ mẫu

| Thuộc tính | Giá trị |
|---|---|
| Pháp nhân | VN01 |
| Plant / kho | HN01 / WH-RM01 |
| Vật tư | MAT-PKG-01 |
| Valuation class | 3000 |
| Movement type | 101 — nhập mua theo ví dụ |
| Chứng từ vật tư | GR-261201-0081 |
| Chứng từ kế toán | FI-261201-0094 |
| Ngày post | 01/12/2026 |
| Số lượng | 1.200 kg |
| Đơn giá | 20.000 VND/kg |
| Giá trị | 24.000.000 VND |
| Tài khoản Nợ thực tế | EXP-MFG-01 |
| Tài khoản Có thực tế | GRIR-TRADE-01 |

Trong mô hình kế toán đơn giản của bài, bút toán thực tế là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| EXP-MFG-01 — chi phí sản xuất giả định | 24.000.000 | — |
| GRIR-TRADE-01 — hàng nhận chưa hóa đơn giả định | — | 24.000.000 |

Theo blueprint, bút toán mong đợi là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| INV-RAW-01 — tồn kho nguyên liệu/bao bì giả định | 24.000.000 | — |
| GRIR-TRADE-01 — hàng nhận chưa hóa đơn giả định | — | 24.000.000 |

Nếu subledger kho vẫn ghi nhận 1.200 kg với giá trị 24 triệu nhưng GL ghi Nợ tài khoản chi phí, báo cáo tồn kho theo sổ phụ có thể không khớp tài khoản kiểm soát tồn kho trên GL. Chi phí bị ghi tăng và giá trị tồn kho trên GL bị ghi thiếu theo ví dụ. Hệ thống thực tế có thể tạo thêm dòng thuế, chênh lệch giá hoặc tài khoản khác; cần dùng accounting document thực tế để kết luận.

### 6.3. Bảng giá trị trước và sau

| Thứ tự xác định | Tham số | Phạm vi/điều kiện | Trước CHG-FI-042 | Sau CHG-FI-042 | Liên quan tới kết quả |
|---:|---|---|---|---|---|
| 1 | Company code | VN01 | VN01 | VN01 | Xác định pháp nhân và sổ |
| 2 | Chart of accounts | VN01 | COA1 | COA1 | Xác định hệ thống tài khoản |
| 3 | Valuation area | VN01 | VN01 | VN01 | Xác định phạm vi định giá |
| 4 | Valuation grouping | VN01 | 0001 | 0001 | Nhóm quy tắc định khoản |
| 5 | Material valuation class | MAT-PKG-01 | 3000 | 3000 | Phân nhóm định khoản vật tư |
| 6 | Movement type | Nhập mua | 101 | 101 | Xác định sự kiện nhập |
| 7 | Transaction key | Hạch toán giá trị tồn | BSX | BSX | Xác định dòng tài khoản tồn |
| 8 | G/L account mapping | Tổ hợp điều kiện trên | INV-RAW-01 | EXP-MFG-01 | **Thay đổi trọng yếu** |
| 9 | Transaction key | Hàng nhận chưa hóa đơn | WRX | WRX | Dòng đối ứng |
| 10 | G/L account mapping | WRX / VN01 | GRIR-TRADE-01 | GRIR-TRADE-01 | Không đổi trong ví dụ |

Điểm khác biệt nổi bật là ánh xạ của **BSX**. Tuy nhiên, phải kiểm tra rằng:

- Chứng từ GR-261201-0081 thực sự dùng company VN01, valuation area VN01, material MAT-PKG-01 và valuation class 3000.
- Loại giao dịch nhập mua thực sự gọi transaction key BSX trong cấu hình đang áp dụng.
- Không có account modifier hoặc điều kiện chi tiết khác khiến một dòng mapping khác được chọn.
- Gói CHG-FI-042 đã import vào PROD trước thời điểm posting.
- Không có substitution, enhancement hoặc interface mapping ghi đè tài khoản sau bước xác định.

## 7. Ghi lại mốc thay đổi và nguồn bằng chứng

Một bảng before/after không có nguồn và thời điểm chỉ là ghi chú. Mỗi snapshot phải có thể xác minh:

| Bằng chứng | Cần lưu | Câu hỏi trả lời |
|---|---|---|
| Snapshot trước | Export cấu hình, thời điểm, môi trường, bộ lọc và người lấy | Giá trị baseline trước thay đổi là gì? |
| Change request | Mục tiêu, lý do, tác động, người yêu cầu/duyệt | Vì sao thay đổi được đề nghị? |
| Transport/deployment log | Gói, người import, môi trường, timestamp, trạng thái | Khi nào thay đổi được áp dụng? |
| Snapshot sau | Export cùng phạm vi và định dạng | Giá trị sau thay đổi là gì? |
| Audit log | Giá trị cũ/mới, người sửa, thời điểm nếu ERP lưu | Ai đã thay đổi trực tiếp hoặc qua gói? |
| Blueprint/config specification | Giá trị được duyệt và phạm vi dự kiến | Giá trị nào mới là thiết kế đúng? |
| Accounting document | Dòng Nợ/Có, tài khoản, giá trị, ngày post | Hệ thống đã ghi nhận kết quả nào? |
| Master/transaction history | Valuation class, plant, movement, posting input | Giao dịch có thỏa đúng điều kiện không? |
| Test/PoC evidence | Dữ liệu thử, thao tác, kết quả trước/sau | Thay đổi có tạo ra khác biệt có thể tái hiện không? |

### Quy tắc lưu snapshot

1. Dùng cùng bộ lọc và định dạng khi export trước/sau để so sánh công bằng.
2. Lưu file gốc chỉ đọc, người trích xuất, thời gian, môi trường và version.
3. Tạo bản so sánh riêng; không chỉnh sửa file snapshot gốc.
4. Nếu có thể, tính checksum/hash để phát hiện nội dung bị thay đổi sau khi thu thập.
5. Giữ bằng chứng theo chính sách lưu trữ và phân quyền của dự án/doanh nghiệp.
6. Không đưa password, secret, token, thông tin cá nhân không cần thiết vào bảng so sánh.

Nếu không có snapshot trước thay đổi, có thể tái dựng từ backup, transport export, change log, bản cấu hình trong repository hoặc môi trường tham chiếu. Phải ghi rõ nguồn nào là bằng chứng trực tiếp, nguồn nào là bản tái dựng và mức độ tin cậy; không trình bày giá trị suy đoán như dữ liệu lịch sử đã xác thực.

## 8. Quy trình truy nguyên từ bút toán sai

### Bước 1 — Bảo toàn bằng chứng

Ghi lại chứng từ, dòng hạch toán, log, timestamp, phiên bản môi trường và cấu hình hiện tại. Chụp/export bằng công cụ được phép, giữ file nguồn và hạn chế chỉnh sửa trực tiếp trên PROD. Nếu nghi ngờ lỗi đang tiếp tục phát sinh, mở incident và áp dụng biện pháp ngăn tác động theo quy trình quản trị thay đổi/ứng cứu đã duyệt.

### Bước 2 — Tái lập điều kiện nghiệp vụ

Tạo một bản ghi đầu vào của giao dịch: pháp nhân, plant, vật tư, valuation class, movement type, quantity, value, posting date, nguồn giao dịch và trạng thái. Đối chiếu chứng từ gốc với dữ liệu ERP đã nhận. Không chỉ dùng ảnh màn hình tổng hợp nếu có thể truy tới accounting document và material document.

### Bước 3 — Lần theo chuỗi xác định tài khoản

Từ dòng bút toán sai, xác định transaction key hoặc account assignment tương ứng; lần ngược các điều kiện đã chọn: chart, company, valuation area/grouping, movement, valuation class, modifier và mapping tài khoản. Dùng trace/debug/log hoặc chức năng phân tích được sản phẩm hỗ trợ trong môi trường phù hợp.

### Bước 4 — So sánh snapshot trước/sau

So sánh đúng tổ hợp khóa, không so chỉ theo tên tham số. Một dòng mapping có thể tồn tại nhiều biến thể theo pháp nhân, chart, valuation area hoặc modifier. Ghi cả các trường không đổi và các khác biệt có liên quan.

### Bước 5 — Kiểm tra thời điểm áp dụng

Đối chiếu CHG/transport/deployment timestamp với thời điểm chứng từ được post. Nếu gói được import sau chứng từ, thay đổi đó không thể là nguyên nhân trực tiếp của chứng từ trước đó; cần tìm thay đổi khác hoặc sai lệch dữ liệu.

### Bước 6 — Tái hiện trong môi trường cô lập

Dùng bản sao QAS/TEST với cùng release, cấu hình và dữ liệu đại diện. Chạy cùng một giao dịch với cấu hình trước, rồi với cấu hình sau; chỉ thay đổi tham số đang điều tra. So sánh kết quả định khoản và các dòng liên quan. Không tạo giao dịch thử trên PROD và không sửa lịch sử chứng từ chỉ để kiểm tra.

### Bước 7 — Loại trừ nguyên nhân cạnh tranh

Kiểm tra master data, account assignment trên chứng từ, ngày hạch toán, currency/rate, loại giao dịch, interface payload, substitution/validation, enhancement và các gói thay đổi khác. Nếu có nhiều thay đổi cùng lúc, tách từng thay đổi trong test để xác định tác động.

### Bước 8 — Kết luận và xác định phạm vi ảnh hưởng

Kết luận phải chỉ rõ cấu hình nào, giá trị nào, phạm vi điều kiện nào, thời gian áp dụng nào và chứng từ nào bị ảnh hưởng. Không kết luận toàn bộ vật tư hoặc toàn bộ pháp nhân bị lỗi nếu mới chỉ kiểm tra một giao dịch.

### Bước 9 — Phê duyệt sửa chữa và xử lý chứng từ

Chủ tài chính/kế toán xác nhận bút toán đúng; chủ cấu hình/kiến trúc và quản trị thay đổi duyệt cách sửa; đội ERP thực hiện trong quy trình release. Việc đảo bút toán, post lại, điều chỉnh kỳ hoặc xử lý thuế phải theo chính sách và phê duyệt của doanh nghiệp.

### Bước 10 — Kiểm thử hồi quy và giám sát

Chạy lại các kịch bản có liên quan: nhập mua, nhập trả, điều chuyển, xuất dùng, kiểm kê, điều chỉnh, hóa đơn và tích hợp. Đối chiếu subledger–GL và theo dõi các giao dịch mới sau khi sửa để chắc chắn lỗi không tái diễn.

## 9. Phân biệt lỗi cấu hình với các nguyên nhân khác

| Dấu hiệu | Cấu hình | Master data | Transaction | Integration/custom logic |
|---|---|---|---|---|
| Nhiều giao dịch cùng điều kiện sai sau một mốc | Có thể | Có thể nếu master bị đổi | Ít có khả năng nếu dữ liệu đầu vào giống | Có thể nếu interface/extension đổi |
| Một vật tư riêng lẻ sai, vật tư khác đúng | Có thể do valuation class mapping | Rất có thể | Có thể | Có thể do mapping theo mã |
| Cùng chứng từ chạy ở QAS đúng nhưng PROD sai | Có thể do config/version | Có thể do master khác | Có thể do input khác | Có thể do endpoint/code khác |
| Sai chỉ khi giao dịch đến từ WMS | Có thể nếu rule theo nguồn | Có thể | Có thể do payload | Rất cần kiểm tra mapping và API |
| Giá trị cấu hình không đổi, tài khoản vẫn khác | Cần kiểm tra điều kiện chọn khác | Có thể | Có thể | Có thể do substitution/extension |
| Bút toán sai chỉ sau một transport | Khả năng cao nhưng cần tái hiện | Nếu transport thay master/config | Không tự chứng minh | Có thể code thay logic |

Một thay đổi cấu hình có thể chỉ là **tương quan theo thời gian**. Để kết luận nguyên nhân, cần bằng chứng rằng giao dịch dùng đúng nhánh cấu hình đã đổi và kết quả thay đổi khi thay đúng giá trị trong điều kiện thử tương đương.

## 10. Tính phạm vi giao dịch bị ảnh hưởng

Sau khi xác định thay đổi, cần tìm tất cả giao dịch thỏa tổ hợp điều kiện trong khoảng thời gian cấu hình sai có hiệu lực. Không chỉ tìm theo ngày thay đổi hoặc tài khoản sai vì một tham số có thể áp dụng cho nhiều vật tư, plant và loại giao dịch.

### 10.1. Xác định khóa lọc

Ví dụ với tình huống BSX:

- Pháp nhân: VN01.
- Chart of accounts: COA1.
- Valuation area/grouping: VN01/0001.
- Movement type: 101.
- Transaction key: BSX.
- Valuation class: 3000.
- Tài khoản thực tế: EXP-MFG-01.
- Khoảng thời gian: từ thời điểm CHG-FI-042 được áp dụng tới lúc cấu hình được sửa/khôi phục.

Phải kiểm tra cả giao dịch post qua UI, interface, batch và import. Nếu có nhiều plant dùng chung valuation grouping, mở rộng phạm vi theo mapping thực tế, không chỉ dựa vào một kho mẫu.

### 10.2. Bảng impact assessment

| Document ID | Posting date | Entity/plant | Material/class | Transaction key | GL account actual | Amount | Review status |
|---|---|---|---|---|---|---:|---|
| FI-261201-0094 | 01/12/2026 | VN01/HN01 | MAT-PKG-01/3000 | BSX | EXP-MFG-01 | 24.000.000 | Confirmed sample |
| FI-261202-0110 | 02/12/2026 | VN01/HN01 | MAT-PKG-01/3000 | BSX | EXP-MFG-01 | 12.000.000 | Pending review |
| FI-261203-0135 | 03/12/2026 | VN01/HCM01 | MAT-PKG-02/3000 | BSX | EXP-MFG-01 | 8.000.000 | Pending review |

Các dòng là ví dụ giả định. Tổng giá trị chưa được coi là số điều chỉnh cuối cùng cho tới khi đối chiếu từng chứng từ, hàng trả/đảo, hóa đơn, định giá và kỳ kế toán. Cần giữ cả dòng đúng và dòng sai trong báo cáo phân tích để kiểm tra độ chính xác của điều kiện lọc.

### 10.3. Phân loại ảnh hưởng

- **Confirmed error:** đã đối chiếu chứng từ, cấu hình áp dụng và bút toán sai.
- **Potentially affected:** thỏa điều kiện cấu hình trong khoảng thời gian nhưng chưa kiểm tra từng chứng từ.
- **False positive:** thỏa một phần điều kiện lọc nhưng thực tế dùng nhánh cấu hình khác.
- **Not affected:** giao dịch nằm ngoài phạm vi hoặc dùng cấu hình đúng.
- **Unknown:** thiếu log/snapshot nên chưa đủ bằng chứng kết luận.

Không gộp Potentially affected và Confirmed error thành một con số duy nhất nếu báo cáo cho controller hoặc ban chỉ đạo. Ghi rõ dữ liệu thiếu và kế hoạch xác minh.

## 11. Đề xuất sửa cấu hình có kiểm soát

Khi xác nhận sai mapping, không sửa trực tiếp một giá trị trên PROD rồi kết thúc incident. Cần kiểm soát thay đổi từ thiết kế tới triển khai:

1. Xác nhận giá trị mong đợi với blueprint, chủ quy trình và controller.
2. Kiểm tra tài khoản đích còn hiệu lực, đúng chart, pháp nhân và loại tài khoản.
3. Đánh giá các tổ hợp điều kiện khác đang dùng cùng mapping để tránh sửa một nhóm gây sai nhóm khác.
4. Tạo change request hoặc defect record, nêu root cause và phạm vi.
5. Sửa cấu hình trong DEV/TEST theo quy trình; không tạo thay đổi ngoài baseline.
6. Chạy unit/config test, SIT và regression cho tất cả nhánh liên quan.
7. Được phê duyệt trước khi transport/import lên môi trường kế tiếp và PROD.
8. Chụp snapshot trước triển khai, ghi mã transport, người thực hiện và thời điểm.
9. Xác minh sau triển khai bằng một giao dịch thử được phép và các giao dịch đầu tiên có giám sát.
10. Đối soát subledger–GL và đóng incident khi evidence, impact review và xử lý chứng từ đã được chấp nhận.

Nếu phải khôi phục giá trị cũ, vẫn cần change approval và test. Không mặc định “rollback về trước” luôn đúng: có thể có yêu cầu mới hợp lệ hoặc một nhóm khác đang dùng giá trị mới. Quyết định phải dựa trên phạm vi và baseline đã phê duyệt.

## 12. Xử lý chứng từ đã hạch toán sai

Sửa cấu hình chỉ ảnh hưởng giao dịch phát sinh sau khi thay đổi có hiệu lực. Nó không tự sửa các chứng từ đã post.

Các hướng xử lý thường cần controller đánh giá:

- **Reverse and repost:** đảo chứng từ sai và ghi lại chứng từ đúng khi chính sách, kỳ và hệ thống cho phép.
- **Adjustment journal:** lập bút toán điều chỉnh có tham chiếu chứng từ gốc nếu phù hợp.
- **Reopen period:** chỉ khi có lý do và phê duyệt theo quy trình mở kỳ.
- **Current-period correction:** xử lý ở kỳ hiện tại nếu chính sách kế toán cho phép và không làm sai nghĩa vụ báo cáo.
- **Subledger correction:** điều chỉnh từ phân hệ nguồn nếu cần giữ đồng bộ chi tiết với GL; tránh chỉ sửa GL làm lệch sổ phụ.

Chọn phương án phải xem kỳ đã khóa/chốt chưa, báo cáo đã phát hành chưa, thuế và hóa đơn có bị ảnh hưởng không, tồn kho còn bao nhiêu, hàng đã tiêu hao/bán chưa và có cần điều chỉnh giá vốn hay không. Không xóa hoặc sửa trực tiếp lịch sử chứng từ đã post để làm cho số dư “trông đúng”.

## 13. Ma trận truy vết thay đổi cấu hình

Để kết luận có thể kiểm toán, liên kết mọi bước bằng ID:

| Artifact | ID ví dụ | Vai trò |
|---|---|---|
| Incident | INC-FI-2026-018 | Ghi nhận triệu chứng và tác động |
| Requirement/blueprint | REQ-INV-POST-004 / BP-INV-3.2 | Xác định tài khoản đúng đã được duyệt |
| Change request | CHG-FI-042 | Giải thích thay đổi cấu hình |
| Configuration baseline before | CFG-BASE-2026-11 | Giá trị trước thay đổi |
| Configuration snapshot after | CFG-PROD-2026-12-01 | Giá trị sau thay đổi |
| Transport | TR-FI-2026-118 | Chứng minh gói đã được triển khai |
| Comparison | CFG-CMP-001 | Bảng delta trước/sau |
| Accounting document | FI-261201-0094 | Chứng từ tạo ra bút toán sai |
| Test case | SIT-FI-ACCT-021 | Tái hiện và xác minh mapping |
| Impact report | IMP-FI-2026-018 | Danh sách chứng từ bị ảnh hưởng |
| Corrective change | CHG-FI-051 | Gói sửa mapping được duyệt |
| Acceptance | UAT-FI-POST-014 | Owner/controller chấp nhận kết quả |

Các mã chỉ để minh họa. Mỗi artifact phải có đường dẫn hoặc tham chiếu thật trong kho dự án, version, owner và quyền truy cập. Không đưa thông tin nhạy cảm vào tên file hoặc báo cáo chia sẻ rộng.

## 14. Kịch bản kiểm thử trước và sau thay đổi

Một bộ kiểm thử đủ tốt phải xác minh cả kết quả mong đợi và phạm vi **không được thay đổi**.

| Test ID | Kịch bản | Cấu hình | Kết quả mong đợi |
|---|---|---|---|
| CFG-ACCT-01 | Nhập mua vật tư MAT-PKG-01, valuation class 3000 | Mapping đã sửa | Nợ INV-RAW-01, Có GRIR-TRADE-01 |
| CFG-ACCT-02 | Nhập mua vật tư thuộc valuation class khác | Mapping tương ứng của nhóm khác | Không bị đổi tài khoản ngoài phạm vi |
| CFG-ACCT-03 | Xuất dùng vật tư theo movement khác | Quy tắc transaction key xuất dùng | Tài khoản chi phí/tiêu hao theo blueprint |
| CFG-ACCT-04 | Trả hàng nhà cung cấp | Quy tắc return tương ứng | Đảo/ghi giảm đúng tài khoản và tham chiếu chứng từ gốc |
| CFG-ACCT-05 | Nhập kho từ interface WMS | Cùng điều kiện với giao dịch UI | Kết quả định khoản nhất quán, không post trùng |
| CFG-ACCT-06 | Cùng vật tư ở pháp nhân khác | Mapping riêng theo entity/chart | Không dùng nhầm mapping của VN01 |
| CFG-ACCT-07 | Giao dịch ở kỳ đã khóa | Posting period control | Bị chặn/đưa queue theo chính sách; không đổi tài khoản để né lỗi |
| CFG-ACCT-08 | Kiểm tra tồn subledger và GL sau post | Mapping đã sửa | Số lượng/giá trị và tài khoản kiểm soát đối chiếu được |

### So sánh kết quả tái hiện

| Điều kiện thử | Với mapping trước | Với mapping sau | Kết luận |
|---|---|---|---|
| Cùng VN01, MAT-PKG-01, class 3000, movement 101, giá trị 24 triệu | Nợ INV-RAW-01; Có GRIR-TRADE-01 | Nợ EXP-MFG-01; Có GRIR-TRADE-01 | Thay đổi mapping làm đổi tài khoản Nợ trong test cô lập |
| Cùng vật tư, movement xuất dùng | Theo rule xuất dùng đã duyệt | Không đổi nếu không thuộc phạm vi sửa | Kiểm tra không có ảnh hưởng ngoài dự kiến |
| Cùng sự kiện ở VN02 | Mapping VN02 | Mapping VN02 | Không bị thay đổi ngoài pháp nhân VN01 |

Trong ví dụ, kết quả bảng tái hiện được giả định để minh họa. Khi chạy test thật, ghi actual document ID, log, người chạy, thời gian, version và kết quả. Không điền trước Pass hoặc dùng bút toán dự kiến làm bằng chứng đã chạy.

## 15. Những sai lầm thường gặp khi so sánh cấu hình

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ export cấu hình hiện tại | Không biết giá trị trước thay đổi | Lưu snapshot theo baseline và mỗi release |
| So sánh hai môi trường khác scope | Tạo delta giả hoặc bỏ sót khác biệt | Cùng tenant/client, filter, version và điều kiện |
| Chỉ so tên tham số, không so khóa điều kiện | Bỏ qua pháp nhân, plant, valuation class hoặc modifier | Ghi đầy đủ tổ hợp khóa và giá trị |
| Không kiểm tra thời điểm import | Quy nhầm thay đổi cho chứng từ phát sinh trước | Đối chiếu transport/deployment timestamp với posting |
| Kết luận chỉ vì hai việc xảy ra gần nhau | Nhầm tương quan với nguyên nhân | Tái hiện có kiểm soát, loại trừ nguyên nhân khác |
| Sửa PROD trực tiếp | Mất audit, lệch DEV/QAS, khó rollback | Change workflow và transport được duyệt |
| Chỉ sửa GL | Sổ phụ và GL tiếp tục lệch | Xác định điểm sửa ở nguồn nghiệp vụ/subledger |
| Không rà giao dịch cùng điều kiện | Bỏ sót chứng từ bị ảnh hưởng | Impact query theo tổ hợp khóa và thời gian |
| Không kiểm thử nhánh lân cận | Sửa một nhóm làm sai nhóm khác | Regression theo transaction key, entity và master data |
| Không lưu evidence | Không thể giải trình hoặc tái lập kết luận | Comparison ID, snapshot, log, test và approval |

## 16. Tình huống thực hành: truy nguyên tài khoản hạch toán sai

**Bối cảnh giả định:** Một doanh nghiệp dùng chung ERP cho hai pháp nhân VN01 và VN02. VN01 mua vật tư bao bì MAT-PKG-01; VN02 mua vật tư nguyên liệu MAT-RAW-02. Hai vật tư có valuation class khác nhau. Một thay đổi cấu hình được triển khai trong tuần đầu tháng 12.

Thông tin đã thu thập:

| Thuộc tính | Chứng từ A | Chứng từ B |
|---|---|---|
| Pháp nhân | VN01 | VN02 |
| Vật tư | MAT-PKG-01 | MAT-RAW-02 |
| Valuation class | 3000 | 3100 |
| Movement type | 101 | 101 |
| Posting date | 02/12/2026 | 03/12/2026 |
| Tài khoản Nợ thực tế | EXP-MFG-01 | INV-RAW-02 |
| Tài khoản Nợ mong đợi theo blueprint | INV-RAW-01 | INV-RAW-02 |
| Tài khoản Có | GRIR-TRADE-01 | GRIR-TRADE-02 |

Snapshot và log thay đổi giả định cho biết:

| Config item | Phạm vi | Trước | Sau |
|---|---|---|---|
| BSX account mapping | VN01 / COA1 / valuation group 0001 / class 3000 | INV-RAW-01 | EXP-MFG-01 |
| BSX account mapping | VN02 / COA1 / valuation group 0002 / class 3100 | INV-RAW-02 | INV-RAW-02 |
| WRX mapping | VN01 / COA1 / group 0001 | GRIR-TRADE-01 | GRIR-TRADE-01 |

### Câu hỏi

1. Chứng từ A có đủ dấu hiệu liên quan tới thay đổi mapping không? Cần kiểm tra thêm điều kiện nào?
2. Chứng từ B có phải bằng chứng rằng thay đổi ảnh hưởng toàn bộ ERP không? Giải thích.
3. Bảng before/after cần thêm những trường nào để trở thành bằng chứng có thể kiểm toán?
4. Đề xuất cách tái hiện để kiểm tra quan hệ nhân quả.
5. Nếu phát hiện 12 chứng từ khác dùng cùng tổ hợp VN01/class 3000 trong khoảng thời gian thay đổi, cần phân loại và đối soát ra sao?
6. Sau khi sửa mapping, có thể chỉ kiểm thử một phiếu nhập mua hay không? Cần thêm những nhánh nào?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. A có dấu hiệu mạnh: pháp nhân, chart, valuation group, class và transaction key có vẻ khớp dòng đã đổi; nhưng cần xác nhận plant/valuation area, movement, modifier, ngày import, ngày post, substitution/extension và tài khoản cuối cùng trong accounting document.
2. Không. B dùng VN02, valuation group 0002 và class 3100; dòng mapping của VN02 không đổi. B là một mẫu đối chứng hữu ích nhưng phải xác minh toàn bộ điều kiện và snapshot trước khi kết luận không ảnh hưởng.
3. Thêm Comparison ID, Config path/item ID, môi trường/tenant/release, thời điểm snapshot, thời điểm import, Change/transport ID, người thay đổi/phê duyệt, nguồn export, khóa điều kiện đầy đủ, version và trạng thái xác minh.
4. Trong QAS cô lập, tạo cùng giao dịch A với cùng master/transaction data. Chạy một lần với snapshot trước và một lần chỉ thay mapping BSX sang giá trị sau; so sánh tài khoản Nợ/Có và log xác định tài khoản. Lặp lại ở nhánh VN02/class 3100 để kiểm tra không bị ảnh hưởng. Không thử bằng cách post giao dịch thật trên PROD.
5. Truy vấn theo VN01, chart COA1, group 0001, class 3000, movement/transaction key phù hợp và khoảng thời gian từ lúc import tới lúc sửa. Đối chiếu từng chứng từ, tách Confirmed error, Potentially affected, False positive và Unknown; so sánh subledger–GL, tồn kho, giá vốn, kỳ và báo cáo.
6. Không. Cần kiểm thử nhập mua, trả hàng, xuất dùng, điều chuyển/điều chỉnh nếu dùng chung rule, vật tư class khác, pháp nhân khác, interface WMS, kỳ đã khóa và đối soát tồn kho–GL. Phạm vi test phải dựa trên các nhánh cấu hình bị tác động.

</details>

## 17. Mẫu biên bản kết luận điều tra

Một báo cáo ngắn cho controller, PM và nhóm cấu hình có thể dùng cấu trúc:

| Mục | Nội dung cần ghi |
|---|---|
| Incident / Comparison ID | Mã incident và bộ so sánh |
| Symptom | Tài khoản/số tiền/kỳ/chứng từ sai |
| Expected result | Bút toán theo blueprint/chính sách đã duyệt |
| Actual result | Bút toán thực tế và accounting document |
| Scope | Pháp nhân, plant, material class, transaction key, thời gian |
| Config delta | Item, khóa điều kiện, value before/after |
| Change evidence | CR, approval, transport, import time, snapshot |
| Causal test | Môi trường, dữ liệu, thao tác, kết quả trước/sau |
| Alternative causes checked | Master data, transaction, interface, extension, period |
| Root cause | Nguyên nhân được chứng minh hoặc mức độ chưa chắc chắn |
| Impact | Số chứng từ, số lượng, giá trị, kỳ và báo cáo ảnh hưởng |
| Correction | Sửa cấu hình, xử lý chứng từ, owner và thời hạn |
| Regression | Test IDs, actual results, evidence |
| Acceptance | Controller/process owner, IT/config owner, ngày ký |

Kết luận phải phân biệt:

- **Confirmed root cause:** có bằng chứng và tái hiện cho thấy delta gây ra kết quả sai.
- **Probable cause:** phù hợp với dữ liệu nhưng chưa tái hiện hoặc thiếu một số log.
- **Contributing factor:** yếu tố làm tăng tác động nhưng không phải nguyên nhân trực tiếp.
- **Not confirmed:** chưa đủ bằng chứng; ghi rõ phần cần thu thập thêm.

Không dùng từ “đã xử lý xong” nếu chỉ mới sửa cấu hình mà chưa rà chứng từ lịch sử, đối soát và nghiệm thu. Có thể đóng lỗi cấu hình về kỹ thuật nhưng giữ incident kế toán mở cho tới khi controller xác nhận xử lý tác động.

## 18. Checklist vận hành và nghiệm thu

1. **Chứng từ sai được xác định đầy đủ:** document ID, posting date, entity, account, amount và nguồn giao dịch.
2. **Phạm vi so sánh rõ:** environment, tenant/client, release, baseline và khoảng thời gian.
3. **Snapshot trước/sau có nguồn:** cùng bộ lọc, timestamp, người trích xuất và bằng chứng gốc.
4. **Khóa điều kiện đầy đủ:** pháp nhân, chart, valuation area/group, master data, movement, transaction key và modifier.
5. **Thời điểm áp dụng được chứng minh:** change request, approval, transport/import log và effective time.
6. **Delta được phân tích theo tác động:** giá trị đổi, giá trị không đổi, nhóm giao dịch có thể bị ảnh hưởng.
7. **Nguyên nhân được kiểm chứng:** tái hiện trong môi trường cô lập và loại trừ master/transaction/interface/custom logic.
8. **Impact assessment hoàn chỉnh:** phân biệt confirmed, potential, false positive và unknown; đối soát số lượng/giá trị.
9. **Sửa chữa có kiểm soát:** đúng owner, approval, transport, snapshot và kiểm tra sau triển khai.
10. **Chứng từ lịch sử được xử lý:** reverse/repost/adjust/reopen theo chính sách và phê duyệt kế toán.
11. **Regression test đủ nhánh:** pháp nhân, valuation class, movement, interface, kỳ và đối soát liên quan.
12. **Hồ sơ đóng incident đầy đủ:** root cause, evidence, impact, corrective action, test result và chữ ký nghiệm thu.

Lập bảng giá trị cấu hình trước và sau là một bước quan trọng để truy nguyên kết quả hạch toán sai, nhưng bảng chỉ có ý nghĩa khi gắn với **đúng giao dịch, đúng tổ hợp điều kiện, đúng thời điểm áp dụng và bằng chứng triển khai**. Kết hợp snapshot, log thay đổi, chứng từ kế toán, tái hiện có kiểm soát và impact assessment sẽ giúp nhóm dự án tìm nguyên nhân có căn cứ, sửa đúng phạm vi và chứng minh lỗi không tái diễn.
