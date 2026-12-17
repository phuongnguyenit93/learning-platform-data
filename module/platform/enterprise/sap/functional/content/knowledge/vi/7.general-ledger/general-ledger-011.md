# Lần theo đơn mua, nhận hàng có định giá và hóa đơn để xác định bước nào sinh chứng từ FI

## Mục tiêu và phạm vi

Trong một chuỗi mua hàng, số PO, số phiếu nhận hàng và số hóa đơn không thay thế cho số chứng từ kế toán. Câu hỏi cần trả lời là: **nghiệp vụ nào đã được post, nghiệp vụ đó có liên quan đến định giá không, và có bằng chứng nào cho thấy bút toán FI thực tế đã phát sinh?**

Bài này thuộc phạm vi SAP Functional: đọc dữ liệu chủ và thuộc tính nghiệp vụ, lần theo quan hệ chứng từ MM–FI, kiểm tra tài khoản và số tiền, rồi giải thích chênh lệch giữa mua hàng, quản lý tồn kho và tài chính. Người học không cần lập trình hay truy vấn trực tiếp bảng dữ liệu để hoàn thành quy trình kiểm chứng.

Sau bài học, người học có thể:

- Phân biệt purchasing document, material document, supplier invoice document và accounting document.
- Xác định bước sinh FI trong ca mua vật tư nhập kho thông thường: nhận hàng có định giá và post hóa đơn.
- Tìm đúng chứng từ theo PO item, số chứng từ, năm và company code.
- Đọc dòng tồn kho, GR/IR và nhà cung cấp để chứng minh ảnh hưởng kế toán.
- Giải thích trường hợp nhận hàng không định giá, hóa đơn park, hóa đơn chặn thanh toán, nhận hàng từng phần và chênh lệch giá.
- Đưa ra kết luận có phạm vi, thời điểm và bằng chứng thay vì suy đoán từ việc có hay không có một biểu tượng trên màn hình.

Ca chính là mua vật tư trong nước vào tồn kho được định giá, nhận hàng trước rồi post hóa đơn tham chiếu PO. Không xét thuế, ngoại tệ, chi phí vận chuyển, tạm ứng, ký gửi, dịch vụ, stock transport order, subcontracting hoặc settlement tự động trong phép tính chính. Các quy trình đó cần được nhận diện riêng trước khi áp dụng mẫu bút toán.

Thuật ngữ và logic được trình bày theo SAP S/4HANA; một số liên kết SAP ERP được ghi rõ khi dùng để giải thích nghiệp vụ lâu đời. ECC, SAP S/4HANA on-premise, Private Edition và Public Edition có thể khác về ứng dụng, quyền truy cập và phạm vi chức năng. Đường đi trên màn hình là gợi ý để tìm bằng chứng, không phải cam kết mọi hệ thống đều có cùng menu hoặc cùng giao dịch.

## 1. Tách bốn loại chứng từ trước khi tìm FI

Một giao dịch mua hàng tạo ra nhiều lớp thông tin. Lớp mua hàng mô tả yêu cầu đối với nhà cung cấp; lớp kho ghi nhận luồng vật tư; lớp kiểm tra hóa đơn xác nhận khoản được yêu cầu thanh toán; lớp FI ghi nhận tác động lên tài khoản.

| Đối tượng | Nội dung cần đọc | Khóa nên ghi nhận | Có đủ để kết luận đã post FI không? |
|---|---|---|---|
| Purchase order — PO | Nhà cung cấp, item, vật tư, lượng, giá, plant, account assignment, điều kiện GR/IR | Số PO và số item | Không; PO là điểm khởi đầu để lần theo |
| Material document | Hàng nhận hoặc xuất, lượng, movement type, plant, ngày post, chứng từ đảo | Số material document, năm chứng từ, item | Chưa đủ; phải xét tính liên quan đến định giá và chứng từ kế toán liên kết |
| Supplier invoice document trong MM | PO/GR tham chiếu, lượng và giá trị hóa đơn, trạng thái xử lý | Số invoice document và năm chứng từ | Chưa đủ nếu chỉ thấy số; cần phân biệt held, parked và posted |
| Accounting document / journal entry | Company code, trạng thái, ngày post, dòng Nợ/Có, tiền tệ, nguồn phát sinh | Company code, số accounting document, fiscal year | Là bằng chứng FI khi đúng chứng từ và trạng thái posted |

SAP mô tả material document và accounting document là hai chứng từ riêng nhưng liên kết với nhau. Material document được nhận diện bằng số và năm; chứng từ kế toán cần company code, số và fiscal year. Chuyển động liên quan đến định giá có thể tạo **ít nhất một** accounting document, vì vậy không ép mọi ca vào quan hệ một material document tương ứng đúng một FI document. [SAP Learning — Analyzing Material Valuation](https://learning.sap.com/courses/describing-master-data-for-sourcing-and-procurement/analyzing-material-valuation_f73a0789-fa13-42c1-86d1-fe6be79aa124).

Ví dụ, chuỗi “4500007811 → 5000009123 → 5100007821” chưa chứng minh được gì nếu thiếu loại chứng từ, năm và item. Không suy diễn loại chứng từ từ tiền tố 45, 50 hoặc 51: cách đánh số là cấu hình của hệ thống. Cũng không dùng số hóa đơn do nhà cung cấp in trên giấy làm khóa thay thế cho invoice document nội bộ SAP.

Một phiếu bàn giao của kho ngoài hệ thống, một bản scan hóa đơn hoặc thông báo “đã lưu thành công” là bằng chứng nghiệp vụ hữu ích, nhưng vẫn cần nối tới đối tượng SAP và trạng thái của nó. Khi được hỏi “FI đã có chưa?”, hãy trả lời bằng một khóa chứng từ có thể mở lại cùng với trạng thái post và các dòng kế toán.

## 2. Bước nào sinh FI trong ca chuẩn?

### 2.1. Ma trận sự kiện

| Sự kiện trong ca chuẩn | Chứng từ nguồn | Bút toán FI thực tế dự kiến | Điều phải chứng minh |
|---|---|---|---|
| Tạo hoặc phê duyệt PO mua hàng thông thường | PO | Chưa có bút toán actual chỉ từ việc tạo/phê duyệt PO | Đúng là PO thông thường; chưa có sự kiện tài chính tiếp theo |
| Post nhận hàng có định giá | Material document | Có ảnh hưởng kế toán của nhận hàng | Đúng item, định giá phù hợp, mở được accounting document liên kết |
| Chỉ simulate hóa đơn | Kết quả mô phỏng | Chưa phải bút toán đã post | Phân biệt màn hình xem trước với kết quả Post |
| Hold hóa đơn | Invoice document ở trạng thái hold theo ứng dụng | Chưa post actual FI | Đọc trạng thái, không suy ra từ số invoice |
| Park hoặc save as completed | Chứng từ invoice được lưu; có thể có FI document ở trạng thái park | Chưa phải account movements đã post | Kiểm tra loại trạng thái FI, không đồng nhất parked với posted |
| Post hóa đơn | MM invoice document và accounting document liên quan | Có, nếu post thành công | Chứng từ FI thực tế, dòng nhà cung cấp và dòng đối ứng |
| Thanh toán hóa đơn | Chứng từ thanh toán riêng | Có nghiệp vụ tài chính tiếp theo | Không gán ngày thanh toán cho ngày post hóa đơn |

Tài liệu SAP về incoming invoice phân biệt chứng từ mua hàng, chứng từ vật tư và chứng từ kế toán, đồng thời xác định nhận hàng có định giá và post hóa đơn là các sự kiện tạo tác động FI trong chuỗi này. [SAP Help — Incoming Invoice, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/dc6eb6531de6b64ce10000000a174cb4.html).

“PO chưa sinh actual FI” không có nghĩa PO không tạo ra thông tin tài chính ở bất kỳ đâu. Commitments, kiểm soát ngân sách hoặc predictive accounting có thể được sử dụng tùy phạm vi triển khai. SAP phân biệt predictive entries trong extension ledger với nghiệp vụ thực tế và yêu cầu kích hoạt, cấu hình riêng. Khi xem báo cáo, phải biết dữ liệu đang là actual hay dự báo/cam kết trước khi kết luận. [SAP Learning — Maintaining Ledgers in Financial Accounting](https://learning.sap.com/courses/maintaining-financial-accounting-core-settings/maintaining-ledgers-in-financial-accounting).

### 2.2. Nhận hàng có định giá là điểm nối MM sang FI

Khi post GR tham chiếu PO, lịch sử của PO item được cập nhật. Material document ghi bằng chứng chuyển động vật tư; nếu GR có định giá thì accounting document ghi ảnh hưởng kế toán được tạo thêm. Movement type tham gia kiểm soát cập nhật và xác định tài khoản cùng các yếu tố khác; chỉ đọc movement type chưa đủ để suy ra toàn bộ bút toán. [SAP Learning — Posting a Goods Receipt](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/posting-a-goods-receipt).

Đối với vật tư tồn kho trong ca chuẩn, vai trò tài khoản thường được đọc như sau:

| Dòng tại GR | Ý nghĩa cần giải thích |
|---|---|
| Nợ tài khoản tồn kho | Giá trị vật tư thuộc phạm vi định giá đã tăng |
| Có tài khoản GR/IR | Giá trị nhận hàng đang chờ đối chiếu với hóa đơn |
| Chưa có dòng công nợ nhà cung cấp của hóa đơn | Ca này chưa post supplier invoice |

GR/IR là tài khoản trung gian giữa nhận hàng và nhận hóa đơn. Có số dư Có GR/IR sau GR không phải bằng chứng đã có khoản phải trả trên tài khoản nhà cung cấp. Để trả lời câu hỏi về công nợ, phải kiểm tra dòng supplier trong chứng từ hóa đơn và tình trạng khoản mục nhà cung cấp.

SAP minh họa bút toán nhận hàng vào tồn kho bằng Nợ stock và Có GR/IR; kiểm soát giá của vật tư là một yếu tố cần xem khi giải thích giá trị ghi nhận. [SAP Learning — Managing Goods Movements](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-goods-movements_d7cf8543-eb45-490b-810a-237bbd17485f).

### 2.3. Post hóa đơn là sự kiện khác với nhận hàng

Với hóa đơn đúng lượng, đúng giá sau GR trong ca đơn giản:

| Dòng tại IR | Ý nghĩa cần giải thích |
|---|---|
| Nợ GR/IR | Đối ứng với giá trị đã ghi Có khi nhận hàng |
| Có nhà cung cấp | Ghi nhận nghĩa vụ phải trả theo hóa đơn đã post |
| Không cộng thêm lần nữa toàn bộ giá trị vào tồn kho | Hàng đã được ghi nhận ở GR; IR xử lý đối chiếu và khoản phải trả |

Việc post invoice cập nhật thông tin MM và FI; những chứng từ lưu để xử lý tiếp hoặc gặp lỗi trong xử lý nền cần được phân biệt với kết quả post thành công. [SAP Help — Invoice Processing, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f3419342409c4a7cb0b2d27f801d38b1/ab6fb6531de6b64ce10000000a174cb4.html?locale=en-US).

Công nợ phát sinh ở IR không đồng nghĩa tiền đã ra khỏi ngân hàng. Nếu báo cáo sau IR cho thấy nhà cung cấp còn khoản mục mở, điều đó có thể hoàn toàn đúng vì chưa đến bước thanh toán. Phải giữ riêng ba câu hỏi: hóa đơn đã post chưa, có được thanh toán hay đang bị chặn, và đã thanh toán/clearing chưa.

## 3. Chuẩn bị bộ dữ liệu để lần theo một PO item

Bắt đầu từ item cụ thể, vì một PO có thể chứa nhiều vật tư, plant, loại account assignment hoặc điều kiện nhận hàng khác nhau. Suy từ tổng tiền header sang một dòng GR rất dễ ghép nhầm.

| Nhóm dữ liệu | Giá trị cần thu thập | Vì sao cần |
|---|---|---|
| Phạm vi hệ thống | Hệ thống/tenant, company code, plant, kỳ cần xem | Tránh tìm đúng số ở sai môi trường hoặc sai công ty |
| PO item | PO, item, vật tư/mô tả, nhà cung cấp | Nối đúng chuỗi nghiệp vụ |
| Đơn vị và lượng | Đơn vị đặt hàng, đơn vị giá, lượng đặt/nhận/lập hóa đơn, quy đổi | Tránh so lượng “hộp” với lượng “cái” hoặc giá cho 100 đơn vị với giá cho 1 đơn vị |
| Giá trị | Net price, price unit, tiền tệ, điều kiện giá liên quan | Thiết lập số dự kiến có điều kiện |
| Account assignment | Mua tồn kho hay tiêu dùng, tài khoản/đối tượng chi phí phù hợp | Dự kiến Nợ tồn kho hay Nợ chi phí/đối tượng khác |
| Điều kiện GR/IR | GR dự kiến, non-valuated GR, IR dự kiến, GR-based IV | Xác định nhánh quy trình, không đồng nhất các cờ |
| Nguồn và trạng thái | GR/IR, reversal, parked/posted, payment block | Tính đúng phần thực sự đã post |
| Thời gian | Document date, posting date, fiscal year, thời điểm nhập | Đối chiếu đúng kỳ và mốc chốt |
| Góc nhìn kế toán | Ledger, loại tiền tệ, cách hiển thị Nợ/Có | Tránh cộng lặp giữa các góc nhìn |

Không sửa thuộc tính PO để “làm cho bút toán giống ví dụ”. Mục tiêu ở đây là giải thích chứng từ hiện hữu theo quy trình được cấu hình. Nếu thông tin PO hiện tại khác điều kiện lúc GR đã post, cần kiểm tra lịch sử thay đổi và bằng chứng tại thời điểm phát sinh, thay vì coi trạng thái hiện tại là bằng chứng duy nhất cho quá khứ.

Có thể lập phiếu theo dõi ngắn ngay trong tài liệu làm việc của tổ chức:

```text
Phạm vi: hệ thống/tenant ..., company code ..., mốc chốt ...
PO/item: ...
Nhánh nghiệp vụ: stock / consumption / trường hợp khác ...
GR: material document + year + item; trạng thái/đảo ...
FI của GR: company code + document + fiscal year; trạng thái ...
IR: invoice document + year; trạng thái ...
FI của IR: company code + document + fiscal year; trạng thái ...
Ledger và tiền tệ đang đối chiếu: ...
Kết luận: sự kiện nào đã post FI; số dư còn lại được giải thích bằng ...
```

Đây là cấu trúc bằng chứng, không phải mẫu yêu cầu tạo bút toán hoặc thay đổi hệ thống.

## 4. Quy trình lần theo từ PO tới FI và kiểm tra ngược

### Bước 1 — Xác nhận PO item và dự kiến ảnh hưởng

Mở PO bằng ứng dụng hoặc chức năng hiển thị được cấp quyền. Ghi lại thông tin trong bảng ở phần trước, đặc biệt là item, plant, account assignment, dấu hiệu non-valuated GR và GR-based IV.

Viết dự kiến trước khi mở FI: “Đây là mua tồn kho, GR có định giá; nếu post GR thành công thì kỳ vọng có bút toán tăng tồn kho và Có GR/IR”. Dự kiến này giúp phát hiện bất thường; nó chưa phải kết quả kiểm tra.

### Bước 2 — Mở lịch sử PO hoặc process flow ở cấp item

Lọc đúng item, nhận diện từng dòng GR, invoice, credit memo, reversal hoặc chứng từ khác. Ghi loại nghiệp vụ và trạng thái cùng số chứng từ, không chép riêng một cột số.

Trong các quy trình SAP S/4HANA được SAP mô tả, có thể mở material document từ process flow của PO item trong Manage Purchase Orders, rồi xem accounting document từ material document. Một số tính năng PO yêu cầu các ứng dụng Advanced thay vì ứng dụng Fiori tương ứng; vì vậy cần dùng đường đi mà hệ thống thực tế hỗ trợ. [SAP Learning — Carrying out Procurement of Direct Materials Solution Process Steps](https://learning.sap.com/courses/detailing-procurement-of-direct-materials/carrying-out-procurement-of-direct-materials-solution-process-steps_df81d8a6-5c63-4a5e-8074-1b50d0223d2d).

Không đếm số dòng lịch sử rồi tuyên bố có bấy nhiêu bút toán FI. Một dòng lịch sử có thể là chứng từ đã đảo, invoice park hoặc nghiệp vụ không làm thay đổi giá trị kế toán. Process flow là bản đồ để mở chứng từ, không thay thế việc đọc chứng từ đích.

### Bước 3 — Mở material document và accounting documents liên quan

Đối với từng GR cần xem:

1. Đúng PO/item và material document/year/item.
2. Đúng vật tư, lượng, đơn vị, plant và movement type.
3. Ngày post thuộc kỳ cần đối chiếu.
4. Có quan hệ đảo hoặc nhận hàng trả lại không.
5. Danh sách accounting documents liên kết, company code và fiscal year.
6. Trạng thái FI và các dòng Nợ/Có thực tế.

Nếu một material document có nhiều item, phải theo dõi phần đóng góp của item đang xét. Một FI document có thể chứa nhiều dòng hoặc phần phân bổ; tổng chứng từ không nhất thiết bằng giá trị riêng một PO item. Khi có nhiều tài khoản tồn kho, valuation hoặc phân chia bổ sung, đối chiếu theo vai trò và phạm vi thay vì ép thành hai dòng.

### Bước 4 — Mở invoice document và chứng từ kế toán tiếp theo

Xem nguồn tham chiếu của invoice là PO, GR cụ thể hay nhánh khác. Đọc lượng, số tiền, tiền tệ, tax/delivery costs nếu có, sau đó đọc trạng thái invoice.

Từ invoice đã post, dùng chức năng follow-on document, accounting document hoặc process flow tương ứng để mở FI. Đối chiếu dòng supplier, dòng GR/IR và các dòng phụ phát sinh. Số MM invoice và số FI thường là hai khóa khác nhau; việc khác số không phải lỗi.

Trong SAP GUI ở hệ thống cho phép giao dịch truyền thống, ME23N thường dùng để hiển thị PO, MIGO để hiển thị material document trong chế độ thích hợp, MIR4 để hiển thị MM invoice và FB03 để xem accounting document. Đây là các điểm vào quen thuộc ở ECC và nhiều hệ thống on-premise/Private Edition; không mặc định chúng sẵn có trong Public Edition. Ở Public Edition, ưu tiên các ứng dụng được cấp quyền và điều hướng liên kết chứng từ. Tài liệu ứng dụng Create Supplier Invoice – Advanced của SAP mô tả các chức năng như simulate, park, post và truy cập account movements trong phạm vi ứng dụng. [SAP Help — Create Supplier Invoice – Advanced](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f9467657a11a0522e10000000a44147b.html?version=LATEST).

### Bước 5 — Kiểm tra ngược từ FI về nguồn

Khi đã mở FI, quay lại nguồn được liên kết và kiểm tra khóa có khớp không. Cần trả lời được: bút toán này do GR hay IR nào sinh ra, thuộc PO item nào, và vì sao số tiền phù hợp hoặc khác dự kiến?

Một dòng text có ghi số PO là dấu hiệu tìm kiếm, chưa đủ chứng minh quan hệ tích hợp. Ưu tiên quan hệ nguồn/follow-on chính thức do hệ thống cung cấp. Bút toán FI nhập tay với mô tả “mua vật tư PO...” không tự trở thành accounting document của material document.

### Bước 6 — Chốt theo thời điểm, ledger và tiền tệ

Đối chiếu theo posting date để xác định bút toán thuộc kỳ nào; document date phản ánh ngày chứng từ theo dữ liệu nhập, còn thời điểm tạo giúp giải thích thứ tự xử lý. Ví dụ, invoice mang ngày 29/11 nhưng post ngày 02/12 sẽ không được tính vào actual của tháng 11 chỉ vì ngày in trên hóa đơn là 29/11.

Khi xem nhiều ledger hoặc nhiều currency type, cùng một nghiệp vụ có thể xuất hiện ở nhiều góc nhìn. Không cộng dòng VND company-code currency với dòng USD group currency; cũng không cộng các ledger thành tổng chi phí mua hàng. Ghi rõ góc nhìn đang dùng trong kết luận.

Kết quả hoàn chỉnh của quy trình là một chuỗi có thể kiểm tra lại:

```text
PO/item
  → GR: material document/year/item
    → FI của GR: company code/document/fiscal year, posted
  → IR: invoice document/year, posted
    → FI của IR: company code/document/fiscal year, posted
  → Đối chiếu số tiền và trạng thái ở mốc chốt
```

Nếu một nhánh không có FI đúng theo tính chất nghiệp vụ, ghi lý do và bằng chứng của nhánh đó; không tự điền một số chứng từ để làm đầy sơ đồ.

## 5. Ca chính: 10 vật tư, nhận đủ rồi post hóa đơn

### 5.1. Dữ kiện giả lập

Ca này được dựng để luyện cách đọc chứng từ, không phải bộ mã cấu hình dùng chung cho SAP.

| Thuộc tính | Giả định |
|---|---|
| Company code / plant | V100 / P100 |
| PO và item | 4500007811 / 10 |
| Vật tư | MAT-01, mua vào tồn kho được định giá |
| Lượng đặt | 10 EA |
| Giá | 500.000 VND cho 1 EA |
| Giá trị PO | 5.000.000 VND |
| Kiểm soát giá trong ca này | Standard price; giá chuẩn bằng giá PO |
| Nhận hàng | 10 EA, GR có định giá, không bị đảo |
| Hóa đơn | 10 EA, 5.000.000 VND, post sau GR |
| Loại tiền đối chiếu | VND; không có chênh lệch tỷ giá |
| Các yếu tố loại trừ | Thuế, chi phí giao hàng, chiết khấu, chênh lệch giá, xuất kho và thanh toán |

Tên tài khoản trong bảng biểu thị vai trò nghiệp vụ; số tài khoản G/L thực tế phải được đọc từ hệ thống. Các số chứng từ dưới đây chỉ là nhãn minh họa, không dùng để dự đoán number range tại dự án khác.

### 5.2. Sau tạo và phê duyệt PO

PO được lưu và phê duyệt ngày 03/12. Chưa có GR, IR hoặc thanh toán.

| Chỉ tiêu phát sinh từ ca này | Kết quả |
|---|---:|
| Giá trị đặt mua | 5.000.000 |
| Tăng tồn kho actual | 0 |
| Phát sinh GR/IR actual | 0 |
| Công nợ supplier từ invoice | 0 |

Kết luận phù hợp: “PO 4500007811 item 10 đã được tạo/phê duyệt; tại mốc này chưa có GR/IR và chưa có bút toán FI actual từ chuỗi mua hàng chuẩn đang kiểm tra”. Không diễn đạt thành “SAP chưa lưu thông tin tài chính nào”.

### 5.3. Sau GR có định giá

Ngày 05/12, kho post 10 EA. Ví dụ mở được material document 5000009123, năm 2026, item 1; chứng từ này tham chiếu đúng PO/item. Từ đó mở được FI với khóa V100 / 4900006123 / 2026 và trạng thái posted.

| Bút toán GR | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tồn kho MAT-01 | 5.000.000 | 0 |
| GR/IR | 0 | 5.000.000 |
| Tổng | 5.000.000 | 5.000.000 |

Phép tính dự kiến: 10 × 500.000 = 5.000.000 VND. Chứng từ thực tế khớp cả nguồn, lượng và giá trị trong điều kiện đã nêu. Chỉ thấy Nợ bằng Có chưa đủ, vì một bút toán sai tài khoản hoặc thuộc PO khác cũng có thể cân.

Tại mốc ngay sau GR, tồn kho của ca tăng 5.000.000 và GR/IR có số dư Có 5.000.000. Chưa có dòng supplier của invoice. Điều này trả lời hai câu khác nhau: **GR đã sinh FI**, còn **hóa đơn chưa ghi nhận khoản phải trả supplier**.

### 5.4. Sau post hóa đơn

Ngày 08/12, invoice được post: MM invoice 5100007821 / 2026, tham chiếu PO item 10. Từ invoice mở được FI V100 / 5100004321 / 2026, trạng thái posted.

| Bút toán IR | Nợ (VND) | Có (VND) |
|---|---:|---:|
| GR/IR | 5.000.000 | 0 |
| Nhà cung cấp | 0 | 5.000.000 |
| Tổng | 5.000.000 | 5.000.000 |

Bảng tổng hợp phần phát sinh của ca, với Nợ mang dấu dương và Có mang dấu âm:

| Vai trò tài khoản | GR | IR | Lũy kế |
|---|---:|---:|---:|
| Tồn kho | +5.000.000 | 0 | +5.000.000 |
| GR/IR | −5.000.000 | +5.000.000 | 0 |
| Nhà cung cấp | 0 | −5.000.000 | −5.000.000 |

Sau IR, hàng vẫn có giá trị 5.000.000 trong giả định chưa xuất kho; không trở thành 10.000.000. GR và IR cùng có số tiền 5.000.000 nhưng ghi nhận hai giai đoạn khác nhau, với GR/IR làm cầu nối.

Kết luận cần đủ ba ý: GR và IR đều đã sinh FI; GR/IR của ca có tổng Nợ/Có bằng nhau; supplier vẫn phải trả 5.000.000 vì chưa thanh toán. Bảng trên chỉ phản ánh phần phát sinh của ca, không phải số dư toàn tài khoản nếu hệ thống có số dư đầu kỳ và giao dịch khác.

### 5.5. Vì sao GR/IR bằng 0 chưa chứng minh đã clearing?

“Tổng số tiền Nợ và Có của phạm vi đang chọn bằng nhau” và “các open items đã được quy trình clearing ghép và ghi nhận thông tin clearing” là hai phép kiểm tra khác nhau. Nếu tài khoản được quản lý open item, hãy xem trạng thái khoản mục và chứng từ/ngày clearing trong chức năng được cấp quyền.

SAP mô tả việc reconciliation và clearing của GR/IR bằng xử lý riêng trong tài liệu cho phạm vi SAP S/4HANA on-premise có Universal Parallel Accounting. Không nên từ tổng bằng 0 của ví dụ suy ra mọi hệ thống đã tự hoàn tất cùng quy trình clearing đó. [SAP Help — Reconcile GR/IR Accounts: Business Background, 2022.3 UPA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/14bfe1818e1b4fec9f3e873599e2b754.html?version=2022.3_UPA).

Cũng không suy từ GR/IR bằng 0 sang “nhà cung cấp đã được thanh toán”. Muốn xác nhận thanh toán, cần bằng chứng ở khoản mục supplier và chứng từ thanh toán tương ứng.

## 6. Nhận hàng và hóa đơn từng phần: phải chốt đúng mốc

Ca sau độc lập với bảng chứng từ minh họa ở phần 5, dù dùng cùng điều kiện 10 EA × 500.000 VND. Không cộng hai ca vào một PO thật. Mỗi invoice trong bảng đều đã post; không có đảo, thuế, chênh lệch giá, xuất kho hoặc thanh toán.

| Thời điểm | Sự kiện | Tồn kho tăng lũy kế | GR/IR lũy kế | Công nợ supplier lũy kế |
|---|---|---:|---:|---:|
| T0 | PO 10 EA | 0 | 0 | 0 |
| T1 | GR 6 EA | 3.000.000 | Có 3.000.000 | 0 |
| T2 | IR 6 EA | 3.000.000 | 0 | Có 3.000.000 |
| T3 | GR thêm 4 EA | 5.000.000 | Có 2.000.000 | Có 3.000.000 |
| T4 | IR thêm 4 EA | 5.000.000 | 0 | Có 5.000.000 |

Ở T3, Có GR/IR 2.000.000 là phần hàng đã nhận nhưng chưa có hóa đơn trong ca này. Không gọi đó là “bút toán bị thiếu” nếu invoice cho 4 EA còn lại chưa được post. Muốn chứng minh, mở cả hai GR và invoice 6 EA, rồi đối chiếu phần lượng còn lại.

Mặt khác, báo cáo được chạy tại T2 có GR/IR bằng 0 nhưng PO vẫn còn 4 EA chưa nhận và chưa lập hóa đơn. Vì vậy GR/IR bằng 0 không chứng minh PO đã hoàn thành về lượng. Cần đọc riêng lượng đặt, lượng GR thuần, lượng IR thuần và trạng thái nghiệp vụ.

Có thể dùng phép đối chiếu sau cho **chính ca đơn giản, cùng giá này**:

```text
Lượng nhận chưa được lập hóa đơn = Lượng GR đã post thuần − Lượng IR đã post thuần

Tại T3:
10 EA − 6 EA = 4 EA
4 × 500.000 = 2.000.000 VND Có GR/IR
```

Không áp dụng máy móc công thức lượng × giá PO khi có giá thay đổi, invoice trước GR, chi phí giao hàng, credit memo hoặc đơn vị giá khác. Khi đó phải đối chiếu các dòng tiền thực tế và loại nghiệp vụ thay vì xem công thức này là quy tắc định giá tổng quát.

Một điểm quan trọng khi giải trình cuối kỳ: nêu ngày chốt ngay trong kết luận. “GR/IR của PO item còn Có 2 triệu tại ngày T3 vì 4 EA đã nhận chưa có invoice posted” hữu ích hơn “GR/IR lệch 2 triệu”. Câu đầu đã xác định nguyên nhân và phạm vi kiểm chứng; câu sau chỉ mô tả số.

## 7. Hóa đơn đã lưu, park, posted và chặn thanh toán

### 7.1. Số chứng từ không thay thế trạng thái

Hóa đơn có thể đi qua nhiều trạng thái trước khi actual account movements được post. Bảng sau tập trung vào việc kiểm chứng FI, không mô tả đầy đủ mọi workflow của từng ứng dụng.

| Dấu hiệu thấy trên màn hình | Cách đọc phù hợp |
|---|---|
| Đang nhập hoặc draft | Chưa dùng làm bằng chứng bút toán đã post |
| Simulation hiển thị Nợ/Có cân | Là dự kiến kiểm tra; cần kết quả Post và chứng từ thực tế |
| Held | Đọc trạng thái hold; không đưa số tiền vào tổng posted chỉ vì đã có invoice number |
| Parked | Có thể có FI document dạng parked; phải kiểm tra trạng thái và actual posting |
| Parked and completed | Dữ liệu đã qua bước kiểm tra hoàn thiện tương ứng; vẫn phân biệt với posted |
| Posted | Mở accounting document liên kết để đối chiếu tác động |
| Posted và payment blocked | Kiểm tra FI đã post, đồng thời ghi rõ thanh toán đang bị chặn |
| Reversed/canceled | Giữ cả chứng từ gốc và chứng từ đảo trong chuỗi, tính ảnh hưởng thuần |

Tài liệu SAP S/4HANA hiện hành nêu rằng hold chỉ lưu với kiểm tra tối thiểu; park hoặc save as completed có thể tạo MM invoice và FI document ở trạng thái parked, đồng thời cập nhật lịch sử PO. Save as completed còn có kiểm tra và ảnh hưởng cam kết theo quy trình. Vì vậy câu “park không bao giờ có đối tượng FI hoặc PO history” là không đúng để dùng chung. [SAP Learning — Parking of Documents](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/parking-of-documents).

Điểm quyết định trong bài là **bút toán actual đã post hay chưa**. SAP Help phân biệt việc lưu parked document với các account movements thông thường chỉ được thực hiện khi Post; parked FI không được tính như posted FI của ca chuẩn. [SAP Help — Document Parking, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/84bbba538c95b54ce10000000a174cb4.html).

Ví dụ: sau GR 5 triệu, AP park invoice 5 triệu để chờ xác nhận. Nếu chỉ có parked invoice và chưa có IR posted, bảng actual vẫn là tồn kho Nợ 5 triệu, GR/IR Có 5 triệu, chưa có công nợ invoice posted từ sự kiện đó. Có thể nhìn thấy dữ liệu invoice hoặc parked FI trong các màn hình khác, nhưng không cộng nó thêm vào báo cáo posted của ca.

Khi invoice được Post sau đó, kiểm tra lại trạng thái, chứng từ FI và ngày post thực tế. Không giữ nguyên kết luận cũ từ ảnh chụp lúc park; cũng không giả định ngày post luôn bằng ngày park.

### 7.2. Chặn thanh toán khác với chưa post

Hóa đơn có chênh lệch có thể được post và đồng thời bị chặn thanh toán theo tolerance/configuration. Khi đó khoản phải trả và accounting document có thể đã tồn tại. SAP mô tả trường hợp vượt upper tolerance vẫn cho post nhưng tự động payment block. [SAP Learning — Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

Ví dụ kiểm chứng:

```text
Invoice status: Posted
Accounting document: mở được, trạng thái posted
Supplier line: Có 5.000.000 VND
Payment block: có
Kết luận: IR đã sinh FI; invoice đang bị chặn thanh toán.
```

Không đổi kết luận thành “không có FI vì blocked”. Ngược lại, một lỗi không cho phép post, một invoice chờ phê duyệt hoặc một document mới park có thể chưa ghi nhận actual FI. Từ “blocked” trong trao đổi nghiệp vụ phải được làm rõ bằng trạng thái và thông báo cụ thể của đối tượng đang xem.

Trong ứng dụng Create Supplier Invoice của Public Edition, các thao tác simulate, park và post là các bước cần phân biệt; chức năng và quyền thực hiện phụ thuộc ứng dụng và vai trò. [SAP Help — Create Supplier Invoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/01060a2e758f4e8a9d4a7cf07b0ce323.html?workflow-scenario=WS00800251).

## 8. Những thuộc tính làm thay đổi bút toán dự kiến

### 8.1. PO mua tiêu dùng với GR có định giá

Nếu item được mua trực tiếp cho tiêu dùng và có account assignment phù hợp, không mặc định Nợ tồn kho. Trong nhánh giản lược có GR định giá, chi phí/đối tượng account assignment được ghi nhận ở GR, đối ứng GR/IR; IR đối ứng GR/IR với supplier.

| Sự kiện | Nợ | Có |
|---|---|---|
| GR có định giá cho tiêu dùng | Chi phí gắn account assignment phù hợp | GR/IR |
| IR đúng lượng, đúng giá sau GR | GR/IR | Nhà cung cấp |

Vì vậy “không thấy Nợ tồn kho” chưa chứng minh thiếu FI. Cần mở dòng account assignment của PO và đọc đối tượng nhận chi phí. Một invoice có nhiều phân bổ cũng không nhất thiết cho một dòng chi phí duy nhất.

### 8.2. GR không định giá trong nhánh account-assigned phù hợp

Trong nhánh PO có account assignment được cấu hình và sử dụng GR không định giá, GR vẫn có thể tạo material document cho phần nhận hàng, nhưng chưa tạo actual FI tại GR. Khi post IR, chi phí/đối tượng phù hợp được ghi nhận đối ứng supplier trong ca giản lược; không dự kiến cặp GR/IR như ca GR định giá.

| Sự kiện | Chứng từ/ảnh hưởng dự kiến trong ca giản lược |
|---|---|
| PO account-assigned, non-valuated GR | Xác lập điều kiện nghiệp vụ để kiểm tra |
| Post GR | Material document; chưa có bút toán FI của GR |
| Post invoice | Nợ chi phí phù hợp / Có supplier |

SAP mô tả khác biệt kế toán giữa các PO có account assignment, GR có định giá và GR không định giá hoặc không có GR trong tài liệu SAP ERP. Đây là căn cứ cho nhánh nghiệp vụ nêu trên; không có nghĩa mọi PO stock đều được phép bật non-valuated GR. [SAP Help — Invoices for Purchase Orders with Account Assignment, SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/d339b953495bb44ce10000000a174cb4.html).

Ví dụ độc lập: PO tiêu dùng 2 bộ vật dụng, tổng 1.200.000 VND, account assignment cho cost center CC-ADMIN; GR không định giá hợp lệ. Sau GR chưa có FI không phải lỗi chỉ vì ca stock trước đó có FI. Sau IR đúng số tiền và không có yếu tố khác, dự kiến Nợ chi phí 1.200.000 và Có supplier 1.200.000. Phải xác nhận thực tế bằng chứng từ, không chỉ bằng cờ trên PO.

Account assignment category còn kiểm soát điều kiện GR/IR; việc phân bổ nhiều đối tượng và thay đổi account assignment ở invoice có điều kiện cấu hình riêng. Khi gặp nhiều account assignment, theo dõi phân bổ của đúng item thay vì tự chia đều số tiền. [SAP Learning — Creating Invoices for Purchase Orders with Account Assignment](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/creating-invoices-for-purchase-orders-with-account-assignment).

### 8.3. GR-based invoice verification không phải cờ định giá

Hai câu hỏi phải đọc riêng:

| Thuộc tính | Câu hỏi nó giúp trả lời |
|---|---|
| GR có định giá hay không | Nhận hàng có tạo ảnh hưởng kế toán theo nhánh đang dùng không? |
| GR-based invoice verification | Invoice được kiểm tra/tham chiếu theo các lần GR nào? |

Trong GR-based invoice verification, invoice tham chiếu các lần giao/GR tương ứng và cần có GR trước khi xử lý invoice cho nhánh đó. Đây là cơ chế tham chiếu và kiểm tra, không phải bằng chứng tự thân rằng GR được định giá. [SAP Help — Goods-Receipt-Based Invoice Verification, SAP ERP 6.0 EHP8](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Khi invoice quantity nhỏ hơn tổng GR, cần xem invoice bám vào GR nào nếu quy trình có GR-based IV. Đối chiếu chỉ ở tổng PO có thể che mất việc tham chiếu nhầm lần nhận hàng, đặc biệt khi có nhiều delivery hoặc reversal.

### 8.4. Chênh lệch giá làm xuất hiện thêm tài khoản

Ca chuẩn chọn giá chuẩn bằng giá PO để tập trung vào thời điểm sinh FI. Nếu vẫn nhận 10 EA, GR 5.000.000 nhưng invoice 5.100.000, một ví dụ với **standard price** và các điều kiện khác giữ nguyên là:

| Bút toán IR trong ví dụ | Nợ (VND) | Có (VND) |
|---|---:|---:|
| GR/IR | 5.000.000 | 0 |
| Chênh lệch giá | 100.000 | 0 |
| Nhà cung cấp | 0 | 5.100.000 |

Phần chênh 100.000 không chứng minh GR sai hoặc FI bị tạo hai lần. Trước khi kết luận, kiểm tra quantity, price unit, đơn giá invoice và price control.

SAP phân biệt standard price, nơi chênh lệch giá đi vào price difference account, với moving average price, nơi cách phân bổ vào tồn kho/chênh lệch giá còn phụ thuộc stock coverage. Không khẳng định mọi chênh lệch invoice đều tăng tồn kho. [SAP Learning — Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

Đây là ví dụ riêng, không cộng 100.000 vào ca chính. Nếu có thuế, planned delivery costs hoặc ngoại tệ, còn có thể có dòng khác; phải tách từng nguyên nhân khỏi việc xác định sự kiện post.

### 8.5. Đảo, trả hàng và credit memo

Không cộng trị tuyệt đối tất cả dòng lịch sử. Một GR 10 EA rồi đảo toàn bộ có lượng nhận thuần bằng 0; nếu cộng thành 20 EA sẽ tạo ra sai lệch do cách đọc báo cáo.

Đối với chứng từ đã post, lưu quan hệ giữa nguồn gốc và chứng từ đảo, ngày post của từng bên, dấu Nợ/Có và lượng có dấu. Nếu một bên thuộc kỳ trước và bên kia thuộc kỳ sau, ảnh hưởng tại mốc chốt có thể khác ảnh hưởng sau khi cả hai đã được post.

Không đưa ra lệnh chung “luôn hủy invoice trước rồi mới đảo GR” cho mọi nhánh. SAP có các điều kiện riêng cho return delivery/cancellation trong quy trình GR-based IV; trình tự được phép phụ thuộc nghiệp vụ, movement và cấu hình. [SAP Help — Return Delivery, SAP S/4HANA on-premise 2023](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/eb63bd534f22b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest).

Trong bài kiểm chứng, người học chỉ cần nhận diện đủ các liên kết và tính phần thuần. Việc thực hiện đảo hoặc trả hàng phải theo quy trình được cấp quyền của môi trường thực hành/dự án.

## 9. Chẩn đoán khi không thấy FI hoặc GR/IR không như dự kiến

### 9.1. Không thấy FI: kiểm tra tính phù hợp trước

| Quan sát | Câu hỏi cần kiểm tra | Bằng chứng nên lấy |
|---|---|---|
| Chỉ có PO | Đã có GR hoặc IR posted chưa? | Lịch sử item, trạng thái nguồn |
| Có material document nhưng không thấy FI | GR có định giá không? Giá trị có bằng 0 không? | Thuộc tính item và dữ liệu định giá tại thời điểm post |
| Có invoice number nhưng không có actual FI | Held/parked hay posted? Post có báo lỗi không? | Invoice status, thông báo xử lý, FI status |
| Invoice bị payment block | Đã post nhưng chặn thanh toán hay chưa được post? | Dòng supplier, accounting document, payment block |
| Link không mở hoặc kết quả rỗng | Đúng năm, company code, hệ thống và quyền chưa? | Khóa đầy đủ, bộ lọc, thông báo quyền |
| FI có nhưng số tiền khác | Đúng item, quantity, unit, giá và tiền tệ chưa? | PO item, GR/IR items, dòng chênh lệch |
| FI của GR có nhiều dòng | Có nhiều material items, phân bổ hoặc góc nhìn không? | Liên kết nguồn và phạm vi tổng hợp |
| Nguồn dự kiến phải có FI nhưng không xác nhận được | Có lỗi nghiệp vụ/kỹ thuật hoặc update cần kiểm tra không? | Thông báo chính xác, thời điểm, khóa nguồn để phối hợp xử lý |

SAP có KBA về trường hợp không có FI document khi GR; phần công khai đề cập những yếu tố như non-valuated GR và định giá bằng 0. KBA là điểm tra cứu cho tình huống, không thay thế việc kiểm tra chứng từ và không cho phép suy ra giải pháp nằm trong phần cần đăng nhập. [SAP Support — KBA 1629337, No FI Document during GR](https://userapps.support.sap.com/sap/support/knowledge/en/1629337).

Trình tự xử lý có thể dừng ở một kết luận hợp lệ: “Không có FI tại GR do nhánh non-valuated GR phù hợp đã được xác nhận”. Nếu chưa đủ quyền để mở chứng từ, kết luận phải là “chưa xác minh được”, không phải “hệ thống không sinh FI”.

Nếu nhánh thực tế yêu cầu FI mà vẫn thiếu bằng chứng, chuyển thông tin đủ khóa cho người phụ trách MM/FI và hỗ trợ kỹ thuật phù hợp. Không post thêm bút toán FI thủ công chỉ để làm xuất hiện số tiền mong muốn: việc đó có thể ghi trùng sau khi nguyên nhân được xử lý và không khôi phục quan hệ chứng từ nguồn.

### 9.2. Có số dư GR/IR chưa đồng nghĩa cần xóa chênh lệch

Trước hết xác định số dư thuộc PO item nào và mốc thời gian nào. Trong chuỗi nhận hàng trước invoice, số dư Có có thể chỉ là hàng đã nhận đang chờ invoice. Nếu invoice được post trước GR trong nhánh cho phép, cách đọc phải theo trình tự và chứng từ thực tế, không áp ca chính một cách máy móc.

SAP giải thích rằng chênh lệch lượng GR và IR có thể để lại số dư GR/IR; việc còn dự kiến GR hoặc invoice tiếp theo ảnh hưởng đến xử lý. [SAP Help — GR/IR Account Maintenance, SAP ERP](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/5b7fbb536b13b44ce10000000a174cb4.html).

Nếu PO 10 EA mới có GR 6 EA và IR 4 EA cùng giá, phần chờ invoice là 2 EA chứ không phải toàn bộ 6 EA. Nếu đã nhận đủ nhưng invoice 4 EA còn lại đang park, phải báo rõ phần invoice chưa posted. Nếu có reversal, tính thuần từng loại trước khi tìm chênh lệch còn lại.

Không chạy GR/IR account maintenance chỉ để làm số dư bằng 0 trong lúc hàng/hóa đơn tiếp theo vẫn được kỳ vọng. SAP yêu cầu xác lập rằng không còn GR hoặc IR dự kiến cho PO item trước khi bảo trì GR/IR; bảo trì có thể tạo chứng từ riêng và xuất hiện trong lịch sử PO. [SAP Learning — Performing GR/IR Account Maintenance](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/performing-gr-ir-account-maintenance).

Bài này dừng ở việc xác định nguồn và giải thích số dư. Quyết định điều chỉnh, clearing hoặc account maintenance thuộc quy trình đóng kỳ và phê duyệt nghiệp vụ thích hợp.

### 9.3. Viết kết luận đủ kiểm chứng

Một kết luận tốt có bốn phần: phạm vi, sự kiện, bằng chứng và ảnh hưởng.

> Tại ngày 08/12, PO 4500007811 item 10 của V100 có GR 10 EA có định giá và invoice 10 EA đều đã post. Material document 5000009123/2026 liên kết FI V100/4900006123/2026; invoice 5100007821/2026 liên kết FI V100/5100004321/2026. Với VND và điều kiện ca chuẩn, tồn kho tăng 5 triệu, GR/IR có tổng thuần 0 và supplier còn phải trả 5 triệu. Chưa có thanh toán trong phạm vi kiểm tra.

Đây là mẫu viết từ dữ kiện giả lập ở phần 5, không phải kết quả xác nhận trên một hệ thống SAP đang chạy. Trên dự án thật, thay bằng khóa và giá trị đã mở được, kèm giới hạn nếu thiếu quyền hoặc thiếu dữ liệu.

## 10. Bài tập độc lập

### 10.1. Đề bài

Các dữ kiện dưới đây được tạo riêng cho bài tập, không cộng vào bất kỳ ví dụ nào ở trên.

Company code V200 mua vật tư stock MAT-B qua PO 4500090120 item 10, plant P200. Lượng đặt 12 EA; giá PO và standard price đều là 200.000 VND/EA. GR có định giá. Dùng VND, không thuế, không chi phí giao hàng, không chênh lệch giá, không xuất kho, không đảo và chưa thanh toán.

Tại mốc cuối ngày 12/12, người kiểm tra thu được:

| Đối tượng | Dữ liệu quan sát |
|---|---|
| PO | Đã phê duyệt, 12 EA |
| GR-A | Material document 5000091010/2026 item 1, 8 EA; liên kết FI V200/4900090010/2026, posted |
| FI của GR-A | Nợ tồn kho 1.600.000; Có GR/IR 1.600.000 |
| GR-B | Material document 5000091020/2026 item 1, 4 EA; liên kết FI V200/4900090020/2026, posted |
| FI của GR-B | Nợ tồn kho 800.000; Có GR/IR 800.000 |
| Invoice-A | MM invoice 5100092010/2026, 8 EA, 1.600.000; trạng thái posted |
| FI của Invoice-A | V200/5100090010/2026, posted; Nợ GR/IR 1.600.000, Có supplier 1.600.000 |
| Invoice-A — thanh toán | Có payment block, chưa thanh toán |
| Invoice-B | MM invoice 5100092020/2026, 4 EA, 800.000; parked |
| FI liên quan Invoice-B | Có đối tượng FI ở trạng thái parked; chưa có actual posting của IR-B |

Hãy trả lời:

1. Những sự kiện nào đã tạo FI posted trong phạm vi bảng? PO có phải một trong các sự kiện đó không?
2. Có bao nhiêu FI posted được nhận diện rõ trong dữ kiện? Vì sao không đếm thêm parked FI của Invoice-B?
3. Tính phần tăng tồn kho, số dư GR/IR và công nợ supplier từ các nghiệp vụ actual đã post.
4. Payment block của Invoice-A có làm mất FI hoặc công nợ đã post không?
5. Nếu ngày 13/12 Invoice-B được post thành công đúng 800.000 và chưa có sự kiện khác, số dư thay đổi thế nào?
6. Cần kiểm tra gì trước khi nói GR/IR đã được clearing và supplier đã thanh toán?
7. Một đồng nghiệp chỉ tìm “4900090010” nhưng không mở được FI. Bạn yêu cầu bổ sung khóa nào và thực hiện kiểm tra gì trước khi kết luận FI thiếu?

Tình huống phụ độc lập: PO tiêu dùng có account assignment hợp lệ cho cost center, tổng 900.000 VND; GR không định giá đã post, IR chưa post. Người kiểm tra không thấy FI của GR. Có đủ cơ sở báo lỗi chưa? Nếu IR được post đúng 900.000, không có thuế hoặc yếu tố khác, vai trò tài khoản dự kiến là gì?

### 10.2. Phần tự đối chiếu

**Câu 1–2.** GR-A, GR-B và Invoice-A có FI posted được cung cấp rõ ràng, tổng cộng ba chứng từ FI posted trong dữ kiện. Việc PO được phê duyệt chưa phải actual FI của ca chuẩn. Invoice-B và FI parked liên quan chưa được cộng vào tập posted; phải phân biệt trạng thái thay vì đếm mọi số FI xuất hiện.

**Câu 3.** Phần phát sinh tại cuối 12/12:

| Vai trò | Phép tính actual | Kết quả |
|---|---|---:|
| Tồn kho | 1.600.000 + 800.000 | Nợ 2.400.000 |
| GR/IR | Có 1.600.000 + Có 800.000 − Nợ 1.600.000 | Có 800.000 |
| Supplier | Có từ Invoice-A | Có 1.600.000 |

Lượng đã nhận 12 EA và lượng invoice posted 8 EA; phần 4 EA tương ứng 800.000 chưa có IR actual. Invoice-B parked là thông tin giải thích tiến độ xử lý, chưa làm GR/IR actual bằng 0.

**Câu 4.** Payment block không đảo FI của Invoice-A trong dữ kiện. Invoice vẫn posted và công nợ 1.600.000 vẫn tồn tại; bước thanh toán đang bị chặn.

**Câu 5.** Khi Invoice-B post ngày 13/12, dự kiến Nợ GR/IR 800.000 và Có supplier 800.000. Phần tồn kho vẫn Nợ 2.400.000, GR/IR thuần 0, supplier Có 2.400.000 và chưa thanh toán. Đó là kết quả tại mốc mới, không sửa ngược bảng actual của cuối ngày 12/12.

**Câu 6.** Để xác nhận clearing GR/IR, kiểm tra trạng thái open/cleared và thông tin clearing theo tài khoản/quy trình đang dùng. Để xác nhận thanh toán supplier, kiểm tra khoản mục supplier cùng chứng từ thanh toán/clearing thích hợp. Tổng GR/IR bằng 0 và số tiền invoice bằng giá trị PO chưa trả lời được hai việc này.

**Câu 7.** Dùng đầy đủ V200 / 4900090010 / 2026, xác nhận đúng hệ thống/tenant, company code, fiscal year, bộ lọc và quyền. Có thể mở lại qua material document 5000091010/2026 và liên kết FI. Không mở được bằng một số đơn lẻ chưa đủ kết luận hệ thống không tạo FI.

**Tình huống phụ.** Chưa đủ cơ sở báo lỗi. Trước hết xác nhận đúng nhánh non-valuated GR và điều kiện account assignment của item; trong nhánh hợp lệ đã cho, GR không tạo actual FI là dự kiến. Nếu IR sau đó post đúng 900.000 theo các giả định, dự kiến Nợ chi phí phù hợp gắn cost center và Có supplier 900.000. Không dùng bút toán stock/GR/IR của ca chính cho tình huống này.

## 11. Danh sách kiểm tra trước khi kết luận

- Đã khóa phạm vi theo hệ thống, company code, PO item và mốc chốt.
- Đã phân biệt mua stock với mua tiêu dùng và các nhánh đặc biệt.
- Đã kiểm tra tính định giá của GR, account assignment và điều kiện tham chiếu invoice.
- Đã mở chứng từ nguồn với đủ số, năm, item và liên kết tới FI.
- Đã ghi đủ khóa FI: company code, document number, fiscal year.
- Đã phân biệt held, parked, simulation, posted và payment blocked.
- Đã so vai trò tài khoản, số tiền, tiền tệ và ngày post trong cùng góc nhìn.
- Đã tính các chứng từ từng phần và reversal theo ảnh hưởng thuần.
- Đã tách GR/IR thuần bằng 0 khỏi trạng thái clearing, và tách cả hai khỏi việc thanh toán supplier.
- Đã nêu điều chưa xác minh được thay vì biến thiếu quyền hoặc thiếu thông tin thành kết luận lỗi.

Điều cần chứng minh cuối cùng là quan hệ giữa **sự kiện đã post**, **chứng từ nguồn** và **bút toán FI thực tế**. Khi giữ được ba điểm đó, người học có thể giải thích vì sao cùng một PO lại có nhiều chứng từ, vì sao GR có thể đã sinh FI trước invoice, và vì sao một invoice có số nhưng vẫn chưa phải khoản phải trả đã post.
