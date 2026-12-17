# Phân biệt G/L account dùng ghi trực tiếp với reconciliation account

Reconciliation account là một tài khoản G/L, nhưng trong quy trình công nợ thông thường, người dùng không ghi trực tiếp vào nó như một dòng G/L độc lập. Người dùng ghi vào tài khoản supplier hoặc customer; hệ thống đồng thời phản ánh tác động lên tài khoản tổng hợp được xác định.

Sự khác biệt này quyết định việc doanh nghiệp có theo dõi được công nợ theo đối tác, tuổi nợ, đến hạn và thanh toán hay chỉ có một số dư ở sổ cái. Một bút toán cân Nợ/Có và có tên đối tác trong phần diễn giải vẫn có thể sai đường ghi nhận nếu không tạo được khoản mục của đúng đối tác trong sổ phụ.

Bài học này tập trung vào tài khoản G/L và cơ chế reconciliation của **FI-AP/FI-AR thông thường** trong SAP. Các quy trình tài sản, Contract Accounting (FI-CA), chuyển đổi dữ liệu lịch sử và nghiệp vụ đặc thù cần được xác định theo phạm vi riêng; không dùng một ngoại lệ chuyên biệt để thay quy tắc ghi nhận công nợ hàng ngày.

Sau khi học, bạn có thể:

- Nhận biết tài khoản G/L được phép ghi trực tiếp và tài khoản reconciliation dùng cho sổ phụ.
- Phân biệt reconciliation account với cờ Post Automatically Only và open item management.
- Giải thích nơi xác định tài khoản tổng hợp của supplier/customer theo company code.
- Chọn đúng đường nhập chứng từ và đối chiếu sổ phụ với sổ cái.
- Chẩn đoán lỗi ghi trực tiếp bị chặn, tài khoản gán sai hoặc công nợ thiếu trong sổ phụ.
- Kiểm chứng hóa đơn, thanh toán và số dư mà không cộng hai lần cùng một nghĩa vụ.

## 1. Ba đối tượng thường bị gọi nhầm là “tài khoản công nợ”

Trong một hóa đơn supplier có thể đồng thời xuất hiện:

1. **Supplier account:** mã đối tác được dùng làm tài khoản sổ phụ.
2. **Reconciliation account:** tài khoản G/L phản ánh tổng hợp công nợ từ sổ phụ.
3. **Offsetting account:** tài khoản đối ứng như chi phí, GR/IR hoặc tài sản, tùy nghiệp vụ.

Ví dụ giả định: supplier S100 được gán reconciliation account 229100 tại company code C100. Một hóa đơn dịch vụ 30.000.000 VND được ghi với Nợ chi phí và Có supplier S100. Tác động Có 30.000.000 VND đồng thời hiện trên tài khoản G/L 229100.

S100 và 229100 không phải hai chủ thể mà doanh nghiệp nợ hai lần. S100 cho biết nợ ai; 229100 cho biết công nợ đó được tổng hợp vào tài khoản nào trong sổ cái.

| Góc nhìn | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Sổ phụ AP | Nợ supplier nào, từ hóa đơn nào, còn bao nhiêu và khi nào đến hạn? | S100, hóa đơn INV-A, còn nợ 30 triệu |
| Sổ cái | Tổng công nợ thuộc tài khoản G/L nào? | 229100 có tác động Có 30 triệu |
| Đối ứng chi phí/giá trị | Nghiệp vụ làm tăng khoản mục nào? | Chi phí dịch vụ có tác động Nợ 30 triệu |

SAP mô tả reconciliation account là tài khoản G/L nhận cập nhật từ sổ phụ. Trường Reconciliation Account for Account Type trong phần company code của G/L master xác định loại sổ phụ được dùng; AP/AR không cho ghi trực tiếp số tiền vào reconciliation account như một dòng G/L thông thường. [SAP Learning: Maintaining G/L Accounts](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/maintaining-general-ledger-g-l-accounts).

## 2. “Ghi trực tiếp” nói về đường hạch toán

### 2.1. Ghi trực tiếp vào G/L

Trong bài này, ghi trực tiếp nghĩa là nhập hoặc truyền một dòng G/L với số tài khoản G/L làm đối tượng hạch toán. Ví dụ, ghi nhận một khoản chi phí dồn tích bằng Nợ chi phí/Có khoản phải trả dồn tích thông thường, khi thiết kế cho phép.

Một tài khoản G/L được thiết kế cho ghi trực tiếp vẫn có thể nhận bút toán từ giao diện hoặc chương trình tự động. Từ “trực tiếp” không chỉ có nghĩa “gõ bằng tay”. Cần phân biệt đối tượng của dòng hạch toán với cách người dùng khởi chạy giao dịch.

Ngược lại, một tài khoản không phải reconciliation cũng chưa chắc được phép nhập trực tiếp. Nó có thể bị chặn do chỉ cho phép tự động, khóa ghi sổ, loại tài khoản, field status, kỳ hoặc điều kiện ứng dụng.

### 2.2. Ghi vào supplier/customer

Với dòng supplier/customer, người nhập chọn đối tác ở loại dòng tương ứng. Hệ thống xác định tài khoản reconciliation thích hợp và cập nhật công nợ cùng sổ cái trong quy trình FI thông thường.

Đối với supplier, tài khoản reconciliation nằm trong dữ liệu company code của business partner. Khi nhập hóa đơn, hệ thống dùng supplier/invoicing party để xác định tài khoản này. Nhiều supplier có thể cùng được tổng hợp vào một tài khoản reconciliation. [SAP Learning: Maintaining Business Partner Master Data](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-business-partner-master-data_b4f2836d-945e-4ee9-a1b4-312f32d42c6f).

Một nhân viên nhập hóa đơn supplier bằng tay vẫn đang **ghi qua sổ phụ**, dù thao tác là thủ công. Đó không phải bút toán G/L trực tiếp vào reconciliation account.

```text
Nhập hóa đơn supplier bằng ứng dụng phù hợp
    ↓ dòng supplier S100 tại C100
Xác định reconciliation account của S100/C100
    ↓
Cập nhật khoản mục supplier và tác động G/L liên quan
```

Không cần và không được lập thêm một bút toán G/L thứ hai để “đưa công nợ lên sổ cái”. Việc ghi thêm sẽ có nguy cơ làm tăng nghĩa vụ ngoài nghiệp vụ thực tế.

### 2.3. So sánh hai đường ghi nhận

| Tiêu chí | G/L cho phép ghi trực tiếp | Reconciliation account AP/AR |
|---|---|---|
| Đối tượng dòng nhập | Tài khoản G/L | Supplier/customer ở dòng sổ phụ |
| Tài khoản G/L được xác định | Do chọn hoặc được xác định cho dòng G/L | Từ dữ liệu/cấu hình xác định reconciliation phù hợp |
| Chi tiết theo đối tác | Không tự có sổ phụ chỉ vì nhập tên hoặc mã trong diễn giải | Có khoản mục của đối tác thực tế được hạch toán |
| Thanh toán/clearing AP/AR | Một dòng G/L đơn thuần không tạo hóa đơn AP/AR để xử lý | Khoản mục sổ phụ tham gia quy trình công nợ phù hợp |
| Ghi thẳng số G/L trong dòng thông thường | Có thể, nếu mọi điều kiện cho phép | Bị chặn trong quy trình chuẩn đang xét |
| Đối chiếu | Theo tài khoản và các đối tượng G/L | Theo supplier/customer và tài khoản G/L tổng hợp |

Reconciliation account cũng có thể được hiển thị trong chi tiết chứng từ hoặc báo cáo G/L. Nhìn thấy số tài khoản trên một dòng không chứng minh người dùng đã ghi trực tiếp vào nó. Cần đọc loại dòng, account type và liên kết đối tác của chứng từ.

## 3. Nhận biết qua dữ liệu chủ

### 3.1. Kiểm tra G/L tại đúng company code

Không phân loại tài khoản chỉ bằng tên hoặc tiền tố số. Một tài khoản tên “Phải trả nhà cung cấp” có thể bị tạo nhầm thành G/L thông thường. Cần kiểm tra thuộc tính dữ liệu chủ tại company code đang dùng.

| Nội dung kiểm tra | Câu hỏi nghiệp vụ |
|---|---|
| Chart of accounts và company code | Đúng hệ thống tài khoản và phạm vi đang ghi sổ chưa? |
| Reconciliation Account for Account Type | Tài khoản có được xác định là reconciliation; dùng cho loại đối tượng nào? |
| Post Automatically Only | Có bị giới hạn chỉ cho phép bút toán tự động không? |
| Posting block/trạng thái sử dụng | Tài khoản có đang được phép dùng không? |
| Currency, tax và field status liên quan | Dòng dự kiến có đáp ứng các điều kiện còn lại không? |
| Open item management | Tài khoản thông thường có cần quản lý khoản mục mở theo thiết kế không? |

Ở các giao diện thể hiện mã loại tài khoản SAP, D thường chỉ customer, K chỉ supplier/vendor và S chỉ G/L. Cần đọc cả tên trường và ngữ cảnh; đừng nhầm mã loại tài khoản với mã document type hoặc mã supplier.

Nếu tài khoản được khai báo cho customer thì không thể mặc định dùng làm tài khoản reconciliation cho supplier. Việc đều là G/L và đều thuộc nhóm công nợ không làm hai loại có thể hoán đổi tùy ý.

### 3.2. Kiểm tra business partner tại đúng company code

Business partner có dữ liệu chung chưa đủ để ghi công nợ tại mọi company code. Với supplier trong S/4HANA, vai trò kế toán thường là FLVN00, còn FLVN01 phục vụ dữ liệu mua hàng. Phần kế toán được duy trì theo company code. [SAP Learning: Business Partners](https://learning.sap.com/courses/configuring-master-data-in-sap-s-4hana-cloud-private-edition-retail/business-partners-3).

Khi một hóa đơn cho S100/C100 lỗi, hãy kiểm tra:

- Đối tác thực tế là ai, kể cả trường hợp invoicing party khác supplier đặt hàng.
- Đã có dữ liệu kế toán tại C100 hay chỉ có ở company code khác?
- Reconciliation account được gán có tồn tại và hợp lệ tại C100?
- Tài khoản được gán có đúng loại reconciliation cho supplier?
- Có khóa, trạng thái hoặc trường bắt buộc nào ảnh hưởng đến bước ghi không?

Một supplier có thể được gán tài khoản tổng hợp khác nhau tại các company code theo thiết kế. Không sao chép giá trị từ C100 sang C200 chỉ vì muốn cho phép ghi được nhanh.

## 4. Ba thuộc tính độc lập cần phân biệt

### 4.1. Reconciliation account không đồng nghĩa Post Automatically Only

Post Automatically Only ngăn bút toán thủ công vào các tài khoản được cấu hình chỉ cho phép ghi tự động, chẳng hạn một số tài khoản thuế. Đây là cơ chế khác với việc tài khoản G/L nhận cập nhật từ sổ phụ supplier/customer. [SAP Help: Accounts for Automatic Posting Only](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/374bc65375b31e4be10000000a174cb4.html?version=2022.3_UPA).

Hai câu sau vì vậy không tương đương:

- “Không ghi tay được vì đây là tài khoản reconciliation.”
- “Không ghi tay được vì tài khoản chỉ cho phép ghi tự động.”

Cần đọc thuộc tính và thông báo thực tế. Xóa cờ chỉ tự động không biến tài khoản reconciliation thành tài khoản cho phép ghi trực tiếp; bỏ loại reconciliation lại là thay đổi bản chất dữ liệu chủ và có thể phá thiết kế sổ phụ.

### 4.2. G/L clearing account không tự trở thành reconciliation account

GR/IR và bank clearing thường tham gia đối chiếu hoặc clearing. Chúng không vì thế tự trở thành reconciliation account AP/AR. Từ “clearing” nói về ghép và tất toán khoản mục; “reconciliation account” trong bài nói về kết nối sổ phụ với sổ cái.

Một dòng được hệ thống sinh tự động khi nhập kho cũng không tự là reconciliation account supplier. Tài khoản tồn kho và GR/IR có thể được xác định qua cơ chế logistics, trong khi công nợ supplier phát sinh khi bước hóa đơn phù hợp được ghi.

Vì vậy, câu hỏi đúng là: “Tài khoản này có thuộc tính gì và được cập nhật từ đối tượng nào?”, không phải “Tên tài khoản có chữ clearing hoặc nó được hệ thống tự ghi không?”.

### 4.3. Open item management là một câu hỏi khác

Với G/L thông thường, open item management có thể dùng cho tài khoản clearing để theo dõi các khoản chưa được ghép/tất toán. Reconciliation account AP/AR không cần được biến thành một tài khoản G/L quản lý open item độc lập; các khoản mục công nợ được quản lý qua sổ phụ. [SAP Help: Open Item Management for G/L Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/0fa84c9d9c634132b7c4abb9ffdd8f06/972fd3a9952e442cac9b8ae5ba9d629c.html).

Một tài khoản ordinary G/L có bật open item management vẫn không tự tạo công nợ theo supplier. Mã S100 trong Assignment hoặc Text là thông tin bổ sung, không thay cho dòng supplier S100 ở loại tài khoản sổ phụ.

| Cấu hình | Điều chứng minh | Điều chưa chứng minh |
|---|---|---|
| Reconciliation cho supplier | Được thiết kế phản ánh sổ phụ supplier theo cơ chế phù hợp | Không tự chứng minh mọi supplier đã gán đúng |
| Post Automatically Only | Dòng nhập tay bị giới hạn theo quy tắc tài khoản | Không chứng minh tài khoản là reconciliation |
| Open item management trên G/L thường | Có thể quản lý khoản mục G/L mở/đã clear theo thiết kế | Không chứng minh có supplier/customer open item |
| Tên tài khoản chứa “AP” | Mô tả do tổ chức đặt | Không chứng minh thuộc tính hoặc đường hạch toán |

## 5. Chọn đường hạch toán bằng câu hỏi nghiệp vụ

Trước khi chọn tài khoản, hỏi: nghiệp vụ có cần công nợ với một supplier/customer cụ thể không?

| Nhu cầu | Đường ghi nhận cần xem xét |
|---|---|
| Hóa đơn supplier cần theo dõi hạn thanh toán và công nợ | Ghi vào supplier qua quy trình AP phù hợp |
| Hóa đơn customer cần theo dõi thu tiền | Ghi vào customer qua quy trình AR phù hợp |
| Chi phí dồn tích chưa có hóa đơn supplier theo thiết kế | Bút toán G/L vào chi phí và tài khoản dồn tích thông thường |
| Nhập kho có định giá | Giao dịch logistics và tài khoản tự động được xác định |
| Thanh toán một khoản AP | Giao dịch supplier/payment và các tài khoản ngân hàng/clearing thích hợp |
| Điều chỉnh báo cáo cuối kỳ | Quy trình điều chỉnh/đánh giá/phân loại lại được thiết kế cho tình huống |
| Nạp khoản mục mở khi chuyển đổi | Đối tượng migration AP/AR và kế hoạch chuyển đổi đã xác định |

Các đường này không thay nhau chỉ vì cùng tạo ra số dư bảng cân đối. Ghi một hóa đơn supplier vào tài khoản phải trả dồn tích thông thường có thể làm tổng nợ nhìn hợp lý nhưng không có hóa đơn để chương trình thanh toán hoặc báo cáo tuổi nợ của supplier xử lý.

Trong cùng chứng từ AP, dòng chi phí có thể là dòng G/L nhập trực tiếp, còn dòng supplier được phản ánh qua reconciliation account. Không cần gắn nhãn toàn bộ chứng từ là “chỉ trực tiếp” hoặc “chỉ tự động”; hãy phân tích từng dòng.

## 6. Ca thực hành: hai supplier, một tài khoản tổng hợp

### 6.1. Dữ kiện đầy đủ

Mọi mã tài khoản và số chứng từ trong ca là giả định học tập, không phải mã chuẩn SAP hoặc hệ thống tài khoản pháp định của một quốc gia.

Ca chạy trong hệ thống test, company code C100, tiền tệ VND. Tại đầu ca, các tài khoản và supplier dưới đây có số dư bằng không. Không có thuế, chênh lệch tỷ giá, chiết khấu, phí ngân hàng, special G/L, phân loại lại hoặc nghiệp vụ khác. Kỳ, quyền, dữ liệu chi phí và các điều kiện ghi sổ đã hợp lệ.

| Đối tượng | Thiết kế |
|---|---|
| Supplier S100 | Dữ liệu kế toán C100 gán reconciliation account 229100 |
| Supplier S200 | Dữ liệu kế toán C100 cũng gán 229100 |
| G/L 229100 | Reconciliation account cho supplier tại C100 |
| G/L 641900 | Chi phí dịch vụ; cho phép dòng G/L cần dùng trong ca |
| G/L 229900 | Chi phí phải trả dồn tích thông thường; không phải reconciliation |
| G/L 118900 | Outgoing bank clearing dùng cho ca thanh toán |
| Chứng từ I100 | Hóa đơn dịch vụ S100, 30.000.000 VND |
| Chứng từ I200 | Hóa đơn dịch vụ S200, 18.000.000 VND |
| Chứng từ P100 | Thanh toán một phần cho S100, 12.000.000 VND |
| Chứng từ A100 | Dồn tích chi phí độc lập, chưa có hóa đơn AP, 5.000.000 VND |

P100 được xử lý theo **partial payment** trong ca: hóa đơn S100 30 triệu vẫn mở, khoản thanh toán Nợ 12 triệu cũng mở và có liên kết tham chiếu phù hợp. Ca không dùng residual item và chưa thực hiện clearing hai khoản đó. Bước ghi sổ sao kê ngân hàng sau outgoing bank clearing nằm ngoài ca.

Khoản dồn tích A100 là một nghĩa vụ riêng theo thiết kế, không phải ghi lần hai hai hóa đơn I100/I200. Giả định này giúp người học không cộng trùng chi phí và công nợ của cùng một giao dịch.

### 6.2. Bài toán cần giải

Hãy xác định:

1. Dòng nào nhập theo supplier và dòng nào dùng G/L trực tiếp?
2. Tác động vào 229100 sau từng hóa đơn và sau partial payment là bao nhiêu?
3. Sổ phụ S100 và S200 còn số dư nào?
4. A100 có tạo công nợ supplier không?
5. Số tổng hợp phải đối chiếu giữa AP và 229100 là bao nhiêu?
6. Nếu ghi thẳng một dòng G/L Có 229100 để “bổ sung công nợ”, hệ thống nên xử lý như thế nào trong quy trình chuẩn của ca?

### 6.3. Cách ghi và tác động mong đợi

| Chứng từ | Dòng Nợ nhập theo nghiệp vụ | Dòng Có nhập theo nghiệp vụ | Tác động reconciliation |
|---|---|---|---|
| I100 | G/L 641900: 30 triệu | Supplier S100: 30 triệu | 229100 Có 30 triệu |
| I200 | G/L 641900: 18 triệu | Supplier S200: 18 triệu | 229100 Có 18 triệu |
| P100 | Supplier S100: 12 triệu | G/L 118900: 12 triệu | 229100 Nợ 12 triệu |
| A100 | G/L 641900: 5 triệu | G/L 229900: 5 triệu | Không có tác động vào 229100 |

Cột cuối mô tả góc nhìn tổng hợp của các dòng supplier, không phải những dòng Có/Nợ thứ hai phải nhập thêm ngoài chứng từ đã cân.

Sau I100 và I200:

```text
S100: Có 30.000.000
S200: Có 18.000.000
AP tổng hợp: Có 48.000.000
229100: Có 48.000.000
```

Sau P100:

```text
S100 ròng = Có 30.000.000 − Nợ 12.000.000 = Có 18.000.000
S200 ròng = Có 18.000.000
AP ròng = Có 36.000.000
229100 ròng = Có 48.000.000 − Nợ 12.000.000 = Có 36.000.000
```

Không cộng “AP 36 triệu + reconciliation 36 triệu” thành nợ 72 triệu. Đó là hai góc nhìn của cùng 36 triệu công nợ.

### 6.4. Khoản mục mở khác với số dư ròng

Vì ca dùng partial payment chưa clear:

| Supplier | Khoản mục mở Có | Khoản mục mở Nợ | Số dư ròng |
|---|---:|---:|---:|
| S100 | 30.000.000 | 12.000.000 | Có 18.000.000 |
| S200 | 18.000.000 | 0 | Có 18.000.000 |
| Tổng | 48.000.000 | 12.000.000 | Có 36.000.000 |

Một báo cáo chỉ cộng các hóa đơn Có đang mở sẽ cho 48 triệu. Báo cáo đó chưa trừ khoản thanh toán Nợ 12 triệu cũng đang mở. Không lấy 48 triệu so trực tiếp với số dư ròng Có 36 triệu rồi kết luận sổ cái thiếu 12 triệu.

Nếu dùng residual item thay cho partial payment, cấu trúc khoản mục có thể khác. Vì thế, trước khi đối chiếu số lượng và giá trị khoản mục mở, phải biết phương thức xử lý thanh toán thực tế.

### 6.5. Đối chiếu toàn bộ tài khoản trong ca

| Tài khoản/góc nhìn | Số dư hoặc tác động cuối ca |
|---|---:|
| 641900 – chi phí | Nợ 53.000.000 VND |
| 229100 – reconciliation AP | Có 36.000.000 VND |
| 229900 – dồn tích thông thường | Có 5.000.000 VND |
| 118900 – outgoing bank clearing | Có 12.000.000 VND |
| AP S100 + S200 | Có 36.000.000 VND, dùng để đối chiếu 229100 |

Kiểm tra cân đối của các tài khoản G/L được mô hình hóa:

```text
Tổng Nợ = 53.000.000
Tổng Có = 36.000.000 + 5.000.000 + 12.000.000 = 53.000.000
```

Không cộng thêm dòng AP 36 triệu vào Tổng Có: số ấy đã được thể hiện qua 229100. Tài khoản 118900 chưa được đối ứng bằng sao kê trong ca nên còn Có 12 triệu; đó là giới hạn của ca, không tự là lỗi đối chiếu AP.

A100 ghi vào 229900 không tạo khoản mục supplier, vì dữ kiện xác định đây là bút toán dồn tích G/L thông thường. Khi hóa đơn thực tế về sau được ghi, cần quy trình xử lý dồn tích phù hợp để tránh giữ cả chi phí dồn tích lẫn hóa đơn cho cùng nghiệp vụ.

### 6.6. Ca âm: thử ghi thẳng vào 229100

Thực hiện trong môi trường test với chứng từ chưa ghi:

```text
Nợ G/L 641900: 7.000.000
Có G/L 229100: 7.000.000
```

Nếu 229100 thực sự là reconciliation account supplier và ca là ghi G/L trực tiếp thông thường, thao tác này phải bị chặn. Ghi lại thông báo chi tiết và xác nhận không tạo chứng từ ghi sổ ngoài dự kiến.

Kết quả bị chặn là kiểm soát đúng của ca, không phải lý do xóa thuộc tính reconciliation. Hướng sửa nghiệp vụ là chọn supplier và quy trình AP phù hợp nếu đây thực sự là hóa đơn supplier.

Nếu thao tác lại ghi được, chưa vội kết luận cơ chế SAP cho phép ghi trực tiếp vào mọi reconciliation account. Kiểm tra lại company code, thuộc tính master thực tế, loại dòng, ứng dụng và liệu đang sử dụng một quy trình đặc biệt có mục đích khác hay không.

## 7. Ca sai đường ghi nhận: cân sổ nhưng thiếu công nợ supplier

Ca này độc lập với phần 6, bắt đầu từ số dư không, không cộng số tiền với ca trước.

Một nhân viên cần ghi hóa đơn dịch vụ 7.000.000 VND của S300. Họ dùng một tài khoản G/L thường 229800 có tên “Phải trả supplier tạm”, rồi nhập:

```text
Nợ chi phí 641900: 7.000.000
Có G/L thường 229800: 7.000.000
Text: Hóa đơn của S300
```

Giả định 229800 được phép ghi trực tiếp và chứng từ đã ghi thành công. Kết quả:

- Có chi phí và nghĩa vụ ở các tài khoản G/L của chứng từ.
- Không tự có khoản mục AP của S300 chỉ từ dòng Text.
- Báo cáo supplier S300 và quy trình thanh toán AP có thể không tìm thấy hóa đơn đó.
- G/L vẫn cân, nên kiểm tra “tổng Nợ bằng tổng Có” không phát hiện đủ sai sót.

### 7.1. Kiểm tra nguyên nhân

Đọc chi tiết chứng từ và xác nhận dòng Có thực sự là G/L thông thường, không phải supplier. Kiểm tra tài khoản 229800 không có thuộc tính reconciliation và dữ liệu S300/C100 có gán tài khoản reconciliation đúng theo thiết kế.

Nếu chứng từ AP thực tế đã tồn tại ở nơi khác, cần đối chiếu để tránh ghi thêm một hóa đơn trùng. Chỉ tiếp tục sửa khi xác nhận hiện tại chưa có ghi nhận AP đúng cho nghiệp vụ này.

### 7.2. Sửa có dấu vết

Giả định quy trình dự án cho phép đảo và ghi lại trong kỳ thích hợp:

1. Đảo chứng từ G/L sai theo đúng quy trình, giữ liên kết và nguyên nhân.
2. Ghi hóa đơn qua S300 bằng ứng dụng/quy trình AP phù hợp.
3. Đọc khoản mục S300, tài khoản reconciliation thực tế và tài khoản chi phí.
4. Đối chiếu phần G/L sai đã được triệt tiêu và không còn ghi nhận kép.

Trong mô hình đơn giản sau khi sửa:

```text
229800: 0
Chi phí: Nợ 7.000.000
S300: Có 7.000.000
Reconciliation account của S300: Có 7.000.000
```

Không sửa bằng cách chỉ ghi thêm hóa đơn AP mà để nguyên chứng từ G/L sai: cách đó làm chi phí tăng thành 14 triệu và giữ thêm 7 triệu nghĩa vụ trên 229800. Cũng không đổi 229800 thành reconciliation account để mong khoản G/L cũ tự biến thành hóa đơn sổ phụ.

## 8. Đối chiếu sổ phụ và sổ cái với cùng phạm vi

### 8.1. Công thức đối chiếu cơ bản

Trong ca AP đơn giản, không special G/L, không đánh giá/phân loại lại và không đổi tài khoản tổng hợp:

```text
Tổng số dư supplier thuộc phạm vi được chọn
=
Số dư reconciliation account tương ứng
```

Điều kiện quan trọng nằm ở “thuộc phạm vi được chọn”. Chỉ cộng một nhóm supplier rồi so với toàn bộ tài khoản tổng hợp chứa nhiều supplier khác sẽ tạo chênh lệch do chọn mẫu.

Các tham số cần cố định:

| Tham số | Ví dụ lỗi khi không đồng nhất |
|---|---|
| Company code | AP chỉ C100 nhưng G/L gồm cả C200 |
| Key date/kỳ | AP tại cuối tháng nhưng G/L có thêm ngày đầu tháng sau |
| Loại tiền | Một bên dùng document currency, bên kia dùng company code currency |
| Ledger/phạm vi báo cáo | Hai báo cáo lấy phạm vi ghi nhận khác nhau |
| Khoản mục thường/special G/L | AP gồm ứng trước nhưng chỉ so tài khoản công nợ thường |
| Các tài khoản reconciliation | Chỉ lấy tài khoản hiện tại, bỏ qua tài khoản thay thế hoặc lịch sử liên quan |
| Trạng thái/open item | Chỉ lấy hóa đơn mở Có, bỏ thanh toán mở Nợ hoặc dùng trạng thái hiện tại sai key date |
| Bộ lọc/quyền | Người chạy chỉ thấy một số supplier hoặc đơn vị |

Với kỳ đã có số dư đầu, phải tính số dư đầu cộng phát sinh ròng; chỉ cộng phát sinh tháng không thể thay cho số dư cuối. Nếu báo cáo cuối kỳ bao gồm điều chỉnh, đánh giá hoặc phân loại lại, lập cầu nối giải thích các tài khoản liên quan thay vì ép hai tổng khác phạm vi bằng nhau.

### 8.2. Quy trình đối chiếu

1. Chọn một company code, key date, loại tiền và phạm vi ledger phù hợp.
2. Xác định toàn bộ tài khoản reconciliation của nhóm công nợ, gồm các nhánh đặc biệt nếu thuộc phạm vi.
3. Chạy số dư/line item sổ phụ với tiêu chí tương ứng.
4. Chạy số dư/line item G/L cùng phạm vi.
5. Tính chênh lệch bằng dấu Nợ/Có nhất quán.
6. Khoanh đến supplier, chứng từ và dòng phát sinh gây khác biệt.
7. Kiểm tra cấu hình/dữ liệu chủ hoặc nguồn báo cáo trước khi chọn cách sửa.
8. Ghi hồ sơ nguyên nhân và bằng chứng sau xử lý.

Một chênh lệch báo cáo chưa tự chứng minh dữ liệu kế toán bị hỏng. Ca phần 6 cho thấy chỉ bỏ một khoản thanh toán Nợ đang mở đã tạo chênh lệch 12 triệu. Ngược lại, việc hai tổng bằng nhau cũng chưa chứng minh từng supplier đã đúng: hai khoản gán sai đối tác có thể bù nhau ở mức tổng.

### 8.3. Đối chiếu chi tiết ngoài tổng số

Với một hóa đơn mẫu, kiểm tra:

- Đúng supplier/customer, company code và bên xuất hóa đơn thực tế.
- Đúng document number/fiscal year và liên kết nguồn.
- Đúng reconciliation account trên chứng từ đã ghi.
- Đúng số tiền, chiều Nợ/Có, loại tiền, ngày và kỳ.
- Đúng điều khoản thanh toán, ngày đến hạn và trạng thái clearing.
- Có hoặc không special G/L theo đúng thiết kế.
- Dòng chi phí/giá trị cùng đối tượng cost center, order hoặc WBS phù hợp nếu cần.

Ở luồng MM, đọc cả PO, nhập kho, invoice và chứng từ FI liên quan. Ở luồng SD, đọc billing và tài khoản customer được ghi. Công nợ phải đối chiếu với đối tượng thực tế của bước kế toán; không suy từ tên trên một chứng từ nguồn rằng mọi vai trò đối tác đều giống nhau.

## 9. Tài khoản thay thế và các trường hợp cần giới hạn quy tắc

### 9.1. Special G/L vẫn là giao dịch sổ phụ

Special G/L có thể phản ánh giao dịch như ứng trước trên một **alternative reconciliation account**, giúp trình bày riêng với công nợ thương mại thông thường. Người dùng vẫn thực hiện giao dịch của supplier/customer với chỉ báo và quy trình phù hợp, không ghi một dòng G/L độc lập tùy ý vào tài khoản tổng hợp. [SAP Help: Basic Principles of Special G/L Transactions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/6a4fd1538cdf4608e10000000a174cb4.html?locale=en-US).

Ví dụ giả định độc lập: S400 có một hóa đơn thường còn Có 20 triệu và một khoản ứng trước thực tế Nợ 8 triệu qua special G/L. Thiết kế ca phản ánh:

| Khoản mục | Sổ phụ | G/L tổng hợp tương ứng |
|---|---|---|
| Hóa đơn thường | S400 Có 20 triệu | Công nợ thương mại Có 20 triệu |
| Ứng trước thực tế | S400 special G/L Nợ 8 triệu | Tài khoản tổng hợp ứng trước Nợ 8 triệu |

Nếu báo cáo sổ phụ gộp cả hai, số dư ròng là Có 12 triệu. Nhưng so Có 12 triệu với riêng tài khoản công nợ thương mại Có 20 triệu sẽ tạo chênh lệch do phạm vi. Phải tách khoản thường và special G/L hoặc lập cầu nối cả hai tài khoản theo mục tiêu báo cáo.

Không tự bù trừ chúng trên báo cáo tài chính chỉ vì cùng supplier; cách trình bày cần theo thiết kế và nguyên tắc kế toán áp dụng.

Cũng cần phân biệt ứng trước **đã ghi thực tế** với yêu cầu thanh toán/ứng trước dạng noted item. Chẳng hạn, payment request AP được SAP mô tả là noted item, không cập nhật transaction figures. Một yêu cầu được nhìn thấy trên màn hình vì vậy chưa chứng minh đã có nghĩa vụ hoặc dòng tiền ghi sổ. [SAP Help: Entering Payment Requests](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/c025d353c6244308e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001).

### 9.2. Trường cho chọn reconciliation account không biến thành ghi trực tiếp

Một số ứng dụng invoice cho phép chọn alternate reconciliation account nếu đã có cấu hình và tài khoản đáp ứng điều kiện. Public Edition có hoạt động Define Alternative Reconciliation Accounts cho phạm vi này. Khả năng nhập một tài khoản thay thế trong giao dịch supplier invoice không đồng nghĩa mọi tài khoản reconciliation có thể nhận bút toán G/L trực tiếp. [SAP Help: Alternate Reconciliation Account](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/0c67c30acde9468b9f1a43cae130a5a7.html?q=email+template).

Khi tài khoản trên hóa đơn khác master hiện tại, kiểm tra alternative account, special G/L và quy tắc xác định thực tế trước khi gọi là sai. Đồng thời, không mặc định mọi sự khác biệt đều hợp lệ: phải đối chiếu với thiết kế và cấu hình đã phê duyệt.

### 9.3. Đổi master không có nghĩa lịch sử tự viết lại

Giả sử S500 từng được gán reconciliation account R1, sau đó đổi sang R2. Khi đối chiếu, cần đọc tài khoản đã ghi trên từng chứng từ và phân biệt khoản cũ với khoản mới. Không giả định mọi khoản mục cũ tự chuyển sang R2 chỉ vì màn hình master hiện tại hiển thị R2.

Đối với nhu cầu trình bày theo dữ liệu master đã đổi, SAP có quy trình reclassification riêng, chẳng hạn Post B/S Reclassification - Master Data Change trong advanced valuation, với điều kiện cấu hình và thứ tự xử lý riêng. Đây là quy trình có thiết kế, không phải việc ghi tay vào reconciliation account để “dồn số”. [SAP Help: B/S Reclassification by Master Data Change](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/d230dc878a5e427c88d37db7d7f1cd17.html).

Thay thuộc tính của G/L đã có phát sinh cũng cần kiểm tra tính nhất quán và khả năng được hỗ trợ. Tài liệu Public Edition cho landscape hai hệ thống mô tả các kiểm tra và tác động khi thay đổi dữ liệu chủ G/L; không dùng một thao tác sửa master để bỏ qua quy trình điều chỉnh chứng từ. [G/L Account Master Data: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/87e8b621685f4f8591078b9dc8840b78.html).

### 9.4. Quy trình chuyên biệt phải có phạm vi riêng

Quy tắc “không ghi trực tiếp” trong bài áp dụng cho ghi nhận vận hành AP/AR thông thường. SAP có các đối tượng migration chuyên dụng, ví dụ FI - Historical balance hỗ trợ một số dữ liệu lịch sử phục vụ báo cáo với điều kiện riêng. Không dùng mô tả của đối tượng lịch sử này để thiết kế cách nhập hóa đơn AP hiện hành hoặc để sửa sai sổ phụ hàng ngày. [SAP Help: FI - Historical Balance](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/acfecece608a4c11a224ca94c8108eca.html).

Tương tự, FI-CA có thể chuyển tổng sang G/L qua reconciliation key thay vì cơ chế cập nhật từng giao dịch như FI-AP/AR thông thường đang học. Trước khi điều tra độ trễ đối chiếu, xác định rõ loại sổ phụ; đừng kết luận lỗi chỉ vì áp sai mô hình cập nhật. [SAP Help: FI-CA Integration with General Ledger](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fc005cff24e9430691c1e05ffd5f0eee/8fe8c5536a51204be10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001).

## 10. Chẩn đoán lỗi theo đối tượng

### 10.1. Ma trận triệu chứng và cách xác minh

| Triệu chứng | Điều cần kiểm tra | Cách xử lý sau khi xác nhận |
|---|---|---|
| Ghi G/L bị báo tài khoản reconciliation không cho ghi trực tiếp | Loại dòng, thuộc tính G/L tại company code, mục tiêu nghiệp vụ | Dùng supplier/customer nếu nghiệp vụ thuộc sổ phụ; không xóa thuộc tính để vượt lỗi |
| Supplier invoice báo thiếu reconciliation account | Dữ liệu kế toán của đúng supplier/company code | Duy trì master đúng thiết kế và kiểm tra lại |
| Tài khoản gán cho supplier không hợp lệ | Tồn tại tại company code, loại reconciliation, trạng thái | Sửa gán/tài khoản theo thiết kế được xác nhận |
| Có số dư G/L nhưng không thấy hóa đơn supplier | Dòng thực tế là G/L hay supplier; đối tác, bộ lọc và chứng từ nguồn | Nếu ghi sai đường, đảo/sửa theo quy trình và ghi đúng AP |
| Không ghi tay được nhưng tài khoản không phải reconciliation | Post Automatically Only, khóa, quyền hoặc điều kiện khác | Đọc thông báo và sửa đúng điều kiện; không đổi bản chất tài khoản |
| AP và G/L lệch | Key date, loại tiền, supplier, special G/L, clearing, tài khoản đã ghi | Đồng nhất phạm vi rồi khoanh tới chứng từ |
| Master đang là R2 nhưng khoản cũ ở R1 | Lịch sử master, tài khoản thực tế và reclassification liên quan | Lập cầu nối dữ liệu cũ/mới; xử lý cuối kỳ bằng quy trình phù hợp |
| Người dùng thấy tài khoản trên invoice và nghĩ đã ghi trực tiếp | Loại dòng sổ phụ, alternate account, special G/L | Đọc ngữ cảnh và phân biệt chọn tài khoản với đường ghi |
| Thanh toán đã ghi nhưng hóa đơn vẫn mở | Partial payment, residual item hay post on account; trạng thái clearing | Đối chiếu khoản mở Nợ/Có trước khi ghi thêm thanh toán |

Partial payment giữ hóa đơn và khoản thanh toán ở trạng thái mở; residual item có cách xử lý khoản mục khác. Khi dùng các cơ chế này, phải ghi rõ phương pháp để người đối chiếu không nhầm tổng hóa đơn mở với số dư ròng. [SAP Help: Posting Partial Payments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/3cead353ca9f4408e10000000a174cb4.html).

### 10.2. Hồ sơ lỗi đủ để bàn giao

```text
Môi trường/tenant/release:
Company code, key date, ledger và loại tiền:
Supplier/customer hoặc G/L bị ảnh hưởng:
Ứng dụng/giao diện và thao tác:
Document number + fiscal year, hoặc ID chứng từ nguồn:
Loại dòng thực tế: G/L / supplier / customer:
Reconciliation account trên chứng từ:
Reconciliation account hiện tại trong master:
Special G/L hoặc alternative account:
Số tiền, chiều Nợ/Có, trạng thái open/cleared:
Thông báo chi tiết:
Kết quả mong đợi và thực tế:
Giả thuyết cùng bằng chứng:
Người chịu trách nhiệm và phép kiểm tra tiếp:
Điều kiện đóng bằng chứng từ và đối chiếu:
```

Ví dụ một kết luận có thể hành động:

> Hóa đơn 7 triệu của S300 đã bị ghi vào G/L thường 229800 tại C100; dòng Có không có loại supplier. Chưa tìm thấy AP tương ứng sau khi đối chiếu nguồn và phạm vi đầy đủ. Cần đảo bút toán sai theo quy trình và ghi lại qua S300; kết quả đóng gồm 229800 hết tác động của ca, S300 Có 7 triệu và reconciliation tương ứng Có 7 triệu.

Câu “G/L và AP không khớp” chỉ là triệu chứng. Hồ sơ tốt phải chỉ ra chứng từ, tài khoản, phạm vi và phép kiểm tra đã thực hiện.

## 11. Ma trận kiểm chứng trước khi dùng cấu hình

Chạy trong hệ thống test và ghi nhận tác động từng ca:

| Ca | Dữ kiện | Bằng chứng mong đợi |
|---|---|---|
| G/L thông thường | Bút toán trực tiếp hợp lệ theo thiết kế | G/L được cập nhật; không tự có khoản mục supplier/customer |
| Hóa đơn supplier | Chọn supplier có dữ liệu company code đúng | Có AP của đúng supplier và cập nhật reconciliation phù hợp |
| Hóa đơn customer | Chọn customer theo quy trình AR | Có AR của đúng customer và cập nhật reconciliation phù hợp |
| Ghi G/L trực tiếp vào reconciliation | Dùng tài khoản tổng hợp như G/L thường | Bị chặn trong quy trình vận hành đang xét |
| Hai đối tác cùng tổng hợp | Hai supplier dùng cùng reconciliation | Tổng theo supplier khớp tổng hợp; không mất chi tiết từng đối tác |
| Company code thứ hai | Business partner được chuẩn bị tại phạm vi khác | Dùng dữ liệu/tài khoản đúng company code đó |
| Partial payment | Hóa đơn và payment chưa clear | Số dư ròng đúng; hiểu đúng các khoản mở Nợ/Có |
| Special G/L | Ca ứng trước thực tế được thiết kế | Theo đúng tài khoản thay thế và trạng thái sổ phụ |
| G/L chỉ cho tự động | Dòng nhập tay vào tài khoản thuộc giới hạn này | Kết quả phù hợp cờ và quy trình; phân biệt nguyên nhân với reconciliation |
| Sửa sai | Đảo và ghi lại ca sai đường | Không còn tác động sai, có dấu vết và không phát sinh kép |

Nếu phạm vi không có special G/L hoặc alternative account, không cần tự tạo cấu hình chỉ để hoàn thành bảng. Chọn các ca áp dụng cho thiết kế được giao và ghi rõ nhánh chưa thuộc phạm vi.

Trước và sau mỗi ca, kiểm tra không chỉ số dư mà còn đối tác, tài khoản thực tế, khoản mục mở, clearing và chứng từ nguồn. Không tạo bút toán thật trên production chỉ để thử hệ thống có chặn ghi trực tiếp hay không.

## 12. Bài tập tự thực hành

Các bài độc lập, trừ câu nào nhắc trực tiếp ca ở phần 6. Số liệu đều giả định và không có thuế, chênh lệch tỷ giá, chiết khấu hay giao dịch ngoài đề.

### Bài 1: Phân loại theo thuộc tính

Tại C100 có:

| Tài khoản | Thuộc tính |
|---|---|
| A | G/L thường, cho phép ghi trực tiếp theo thiết kế |
| B | Reconciliation cho supplier |
| C | G/L thường, Post Automatically Only |
| D | G/L clearing thường, có open item management |

Một người nói B và C là cùng một loại vì đều không cho nhập tay; D là reconciliation vì có clearing. Hãy sửa hai nhận định này.

### Bài 2: Công nợ theo đối tác

S100 có hóa đơn Có 40 triệu, S200 có hóa đơn Có 25 triệu. Cả hai cùng gán reconciliation R1. S100 có partial payment Nợ 15 triệu còn mở, chưa clear. Đầu ca bằng không.

Tính số dư ròng của từng supplier, tổng AP, số dư R1 và tổng hóa đơn mở Có. Vì sao tổng hóa đơn mở Có khác số dư R1?

### Bài 3: Chi phí tăng gấp đôi

Hóa đơn S300 9 triệu bị ghi sai bằng Nợ chi phí/Có G/L thường T1. Sau đó người dùng ghi thêm hóa đơn đúng Nợ chi phí/Có S300 9 triệu nhưng chưa đảo chứng từ sai.

Tính chi phí, nghĩa vụ trên T1, nghĩa vụ trên reconciliation của S300 và tổng nghĩa vụ do hai bút toán tạo ra. Cần xử lý phần nào?

### Bài 4: Supplier không có dữ liệu company code

Business partner S400 đã có địa chỉ và dữ liệu purchasing organization O100. Khi ghi hóa đơn tại C200, thông báo cho thấy dữ liệu kế toán theo company code chưa đủ.

Có nên ghi trực tiếp vào tài khoản reconciliation của C200 để hoàn thành hóa đơn không? Cần kiểm tra dữ liệu nào?

### Bài 5: Ghi sổ cho customer

Customer K100 tại C100 có reconciliation R2. Ghi hóa đơn bán dịch vụ 50 triệu và nhận tiền 20 triệu theo partial payment. Đầu ca bằng không, không thuế, không giao dịch khác.

Nêu tác động AR và R2 của hai bước, cùng số dư ròng cuối ca. Có cần lập bút toán thêm để chuyển khoản phải thu từ K100 sang R2 không?

### Bài 6: Phạm vi special G/L

Supplier S500 có hóa đơn thường Có 24 triệu và ứng trước thực tế special G/L Nợ 6 triệu. Khoản thường ở R1, ứng trước ở R3.

Báo cáo sổ phụ gộp hai loại có số dư ròng bao nhiêu? Muốn đối chiếu riêng R1 cần chọn phạm vi nào? Có nên coi chênh lệch 6 triệu giữa số ròng gộp với R1 là dữ liệu hỏng ngay không?

### Bài 7: Cùng tổng nhưng sai chi tiết

R1 có số dư Có 30 triệu và tổng hai supplier cũng Có 30 triệu. Tuy nhiên, một hóa đơn 10 triệu đáng ra của S600 lại bị ghi sang S700; cả hai dùng R1.

Phép đối chiếu tổng có phát hiện được sai đối tác không? Cần bằng chứng chi tiết nào để kết luận ca đúng?

### Bài 8: Đọc thông báo ghi trực tiếp

Người dùng thử nhập một dòng G/L vào tài khoản R4 và bị chặn do R4 là reconciliation account cho customer. Họ đề nghị bỏ thuộc tính reconciliation rồi ghi, sau đó bật lại.

Hãy nêu cách xử lý dựa trên mục tiêu nghiệp vụ và vì sao đề nghị này không phù hợp.

## 13. Đáp án tự đối chiếu

### Bài 1

B là tài khoản liên kết sổ phụ supplier với sổ cái. C là G/L thường có giới hạn chỉ ghi tự động; không từ đó suy C là reconciliation. D quản lý khoản mục G/L mở để clearing, không tự là tài khoản tổng hợp AP/AR. Muốn phân loại phải đọc thuộc tính reconciliation riêng.

### Bài 2

```text
S100 ròng: Có 40 − Nợ 15 = Có 25 triệu
S200 ròng: Có 25 triệu
Tổng AP: Có 50 triệu
R1: Có 50 triệu
Tổng hóa đơn mở Có: 40 + 25 = 65 triệu
```

Khoản payment Nợ 15 triệu vẫn mở và chưa được trừ nếu báo cáo chỉ cộng hóa đơn Có. So số dư ròng phải tính cả hai chiều. Không cần và không nên ghi thêm 15 triệu trực tiếp vào R1.

### Bài 3

Chi phí đang Nợ 18 triệu. T1 Có 9 triệu và reconciliation của S300 Có 9 triệu, nên tổng nghĩa vụ G/L do hai bút toán là Có 18 triệu. AP chỉ phản ánh 9 triệu của S300.

Cần xử lý chứng từ G/L sai theo quy trình được duyệt, chẳng hạn đảo khi phù hợp, rồi kiểm tra còn chi phí 9 triệu, T1 hết tác động của ca và AP/reconciliation cùng 9 triệu. Không đảo hóa đơn đúng chỉ vì muốn hai số tổng bớt lệch mà chưa xác định nguồn sai.

### Bài 4

Không dùng ghi trực tiếp vào reconciliation để thay dữ liệu AP thiếu. Kiểm tra vai trò kế toán, dữ liệu company code C200, reconciliation account được gán và tính hợp lệ của tài khoản tại C200, cùng các trường bắt buộc và trạng thái liên quan. Dữ liệu mua hàng O100 không thay phần kế toán C200.

### Bài 5

Hóa đơn ghi Nợ K100 50 triệu và Có doanh thu 50 triệu; R2 nhận tác động Nợ 50 triệu. Thu tiền ghi Có K100 20 triệu và Nợ tài khoản ngân hàng/clearing được thiết kế; R2 nhận tác động Có 20 triệu.

K100 và R2 đều còn số dư ròng Nợ 30 triệu trong ca. Không có bút toán chuyển bổ sung từ K100 sang R2; hai góc nhìn đã cùng phản ánh một khoản phải thu. Với partial payment, cần phân biệt hóa đơn và khoản thanh toán còn mở.

### Bài 6

Số dư ròng gộp là Có 18 triệu. Muốn đối chiếu R1, chỉ lấy khoản thường tương ứng Có 24 triệu; khoản ứng trước Nợ 6 triệu đối chiếu riêng với R3. Khác biệt do gộp phạm vi không tự chứng minh dữ liệu bị hỏng.

### Bài 7

Đối chiếu tổng có thể vẫn khớp vì hai supplier dùng chung R1. Cần đối chiếu đối tác trên hóa đơn nguồn, invoicing party, dòng sổ phụ, company code, số tiền, tham chiếu và các thông tin nghiệp vụ liên quan. Cân tổng không bảo đảm phân bổ đúng từng đối tác.

### Bài 8

Trước tiên xác định đây là hóa đơn/thu tiền/điều chỉnh của customer nào hay là một nghiệp vụ G/L thông thường khác. Nếu thuộc AR, dùng đúng customer và quy trình phù hợp; nếu là G/L khác, chọn tài khoản đúng thiết kế hoặc điều tra lý do chọn R4.

Bỏ thuộc tính rồi bật lại để vượt kiểm soát có thể tạo số dư không có chi tiết sổ phụ và không sửa được mục tiêu nghiệp vụ. Thay đổi master cần quy trình và kiểm tra tính nhất quán riêng, không phải mẹo ghi chứng từ.

## 14. Phiếu kiểm tra khi gặp một tài khoản công nợ

Trước khi xác nhận cấu hình hoặc đóng lỗi, hãy trả lời:

- Tài khoản đang xét là G/L thường hay reconciliation tại đúng company code?
- Nếu là reconciliation, nó dành cho supplier, customer hay một cơ chế khác?
- Người dùng đang nhập một dòng G/L hay một dòng sổ phụ?
- Business partner có dữ liệu kế toán và tài khoản gán hợp lệ tại phạm vi cần dùng chưa?
- Cờ chỉ tự động, khóa và open item management có đang bị nhầm với reconciliation không?
- Tài khoản thực tế của chứng từ có khác master hiện tại vì alternative account, special G/L hoặc lịch sử không?
- Phạm vi báo cáo có cùng key date, loại tiền, ledger và nhóm khoản mục không?
- Số dư ròng đã tính cả khoản mở Nợ và Có chưa?
- Tôi có đang cộng hai lần cùng khoản công nợ từ sổ phụ và sổ cái không?
- Kết quả sửa có giữ dấu vết, đúng đối tác và tránh ghi nhận kép không?

Đường hạch toán đúng phải giữ được cả chi tiết đối tác và số tổng hợp. Khi chứng từ, dữ liệu chủ và phạm vi đối chiếu cùng được xác nhận, người làm SAP Functional có thể giải thích số dư và sửa sai mà vẫn bảo toàn tính nhất quán giữa các phân hệ.
