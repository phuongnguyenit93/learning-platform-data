# Tra khóa, trường số và thuộc tính trong công cụ được cấp quyền

> Trọng tâm của việc tra CDS là tạo được hồ sơ giải thích một dòng đại diện cho điều gì, khóa nào giữ được danh tính dòng và mỗi con số đi kèm ngữ nghĩa nào. Chỉ kết luận trong phạm vi công cụ, phiên bản, tham số và quyền đã được xác nhận; thấy một trường trên màn hình chưa chứng minh trường đó phù hợp để cộng, ghép hay trích xuất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập hồ sơ tra cứu CDS gồm hệ thống, edition/release, công cụ, người dùng, tham số và bằng chứng đã đọc.
- Phân biệt khóa được khai báo, khóa kiểm chứng được trên tập kết quả và khóa cần bổ sung ngữ cảnh nguồn khi tích hợp.
- Ghi đúng vai trò của trường số, trường tiền tệ/đơn vị, thuộc tính và quan hệ tới dữ liệu mô tả.
- Phát hiện kết quả sai do giới hạn preview, thiếu phạm vi quyền, mất thành phần khóa hoặc cộng lẫn đơn vị.
- Bàn giao một danh mục trường có điều kiện sử dụng, ca thử và khoảng chưa xác minh để nhóm Datasphere, BW/4HANA hoặc SAC tiếp tục kiểm chứng.

## 1. Sản phẩm của buổi tra cứu là một hồ sơ có bằng chứng

Yêu cầu “tìm trường doanh thu trong CDS” thường chứa nhiều câu hỏi chưa được nói ra. Doanh thu theo hóa đơn hay theo dòng hạch toán? Số tiền nguyên tệ hay tiền tệ công ty? Một dòng là đầu chứng từ, dòng chứng từ, dòng theo ledger hay một kết quả tổng hợp? Người đang preview được xem những công ty nào?

Nếu chỉ gửi ảnh có cột `Amount`, người nhận vẫn phải đoán tất cả các câu trả lời trên. Đầu ra nên có ba phần nhỏ nhưng đủ dùng:

| Phần bàn giao | Nội dung tối thiểu | Điều chưa được suy từ phần này |
|---|---|---|
| Danh tính đối tượng | Tên kỹ thuật entity, hệ/client hoặc ngữ cảnh tương đương, edition/release, đường công cụ | Không suy tên giống nhau là cùng hợp đồng giữa hai hệ |
| Danh mục trường | Tên kỹ thuật, nhãn, kiểu, vai trò, khóa, tham chiếu tiền tệ/đơn vị, điều kiện sử dụng | Không suy nhãn đẹp là công thức đã được duyệt |
| Phiếu kiểm chứng | Tham số/bộ lọc, quyền, mức giới hạn, tập khóa, kết quả số, ngoại lệ | Không suy một preview nhỏ là toàn bộ dữ liệu sản xuất |

Bài này tập trung vào **tra và kiểm chứng thông tin**, không yêu cầu tạo view, đổi DCL, mở rộng quyền, xuất toàn bộ dữ liệu hay bật một dịch vụ. Khi không có quyền xem phần cần thiết, ghi rõ phần thiếu và đề nghị người phụ trách cung cấp đúng bằng chứng trong phạm vi đã được cho phép.

## 2. Chọn đường tra phù hợp với quyền và hệ thống

### 2.1. View Browser: tra danh tính và metadata theo ngữ cảnh key user

Trong các phiên bản SAP có hỗ trợ, View Browser giúp tìm CDS và xem thông tin như các trường, dimension/measure, annotation và supported capabilities. Bắt đầu từ tên kỹ thuật hoặc câu hỏi nghiệp vụ, rồi mở đúng đối tượng để lập danh mục trường. Ghi cả trang phiên bản tài liệu đã dùng, không lấy hướng dẫn của Public Edition áp lên một hệ khác mà chưa kiểm tra.

Việc đối tượng có mặt trong danh sách chỉ xác nhận khả năng tìm thấy qua đường tra đó. Tách các kết luận sau:

- **Tìm thấy đối tượng:** có entry với tên và mô tả được quan sát.
- **Đọc được metadata:** có bằng chứng về trường, kiểu, annotation hoặc capability liên quan.
- **Được dùng trong mục đích cụ thể:** có release/capability và điều kiện tương ứng.
- **Đọc được dữ liệu:** preview hoặc đường tiêu thụ cho phép người dùng đó thực hiện.

Bốn kết luận có thể khác nhau. Không đổi ô “chưa kiểm tra” thành “không hỗ trợ” chỉ vì tài khoản không có nút hoặc không mở được preview.

### 2.2. ADT: dùng thông tin phần tử khi đã có môi trường phát triển được cấp

Với người được giao ADT và đối tượng phù hợp, thông tin phần tử có thể giúp xem thành phần, tham số và kiểu ngay từ data definition. Tài liệu SAP mô tả chức năng Element Information, gồm thao tác `F2` trong ngữ cảnh editor được hỗ trợ. Ghi rõ đang xem entity, phần tử được expose hay phần tử của nguồn; alias ở lớp trên có thể khác tên gốc.

Không yêu cầu người làm phân tích tự xin quyền phát triển toàn hệ chỉ để hoàn thiện một bảng metadata. Nếu vai trò hiện tại chỉ có View Browser, giữ nguyên đường tra này và chuyển câu hỏi còn thiếu cho người sở hữu mô hình. Không chỉnh source, activate hay thay annotation trong buổi đọc thông tin.

### 2.3. Data Preview: quan sát một kết quả có điều kiện

Data Preview là môi trường thử tập kết quả, không phải giấy chứng nhận tính đúng của báo cáo. Với view có tham số, giá trị nhập ảnh hưởng kết quả; quyền truy cập cũng có thể lọc dữ liệu. Công cụ còn có lựa chọn số bản ghi cần lấy. Vì vậy, hồ sơ preview phải đi kèm điều kiện thực thi.

| Điều cần ghi | Ví dụ cách ghi có thể kiểm chứng |
|---|---|
| Đối tượng thực sự được mở | Entity và release, không chỉ tên tab bị rút gọn |
| Danh tính thực thi | Người dùng thử hoặc role thử được quản lý; không ghi mật khẩu |
| Tham số và bộ lọc | Năm, ledger, công ty, ngày, đồng tiền, giới hạn có hiệu lực |
| Giới hạn dữ liệu | Tối đa 100 dòng; đã thấy hay chưa thấy dấu hiệu còn trang/dòng khác |
| Thời điểm | Thời điểm chạy, mốc nguồn/cutoff nếu đã xác định |
| Loại kết quả | Raw line items, grouped result hay analytical query, theo đúng đường công cụ |
| Bằng chứng | Mã ảnh/biên bản, bảng trường và tập khóa mẫu được phép lưu |

SAP có tài liệu riêng về preview Custom CDS Views cho biết raw line items không được tổng hợp ở màn hình đó, còn hành vi aggregate thuộc đường tiêu thụ tương ứng. Không khái quát rằng mọi màn hình có chữ “preview” đều có cùng hành vi. Luôn xác nhận loại công cụ và cấp chi tiết thực tế.

## 3. Tra khóa mà không nhầm với tính duy nhất của dữ liệu

### 3.1. Ba lớp thông tin phải ghi riêng

| Lớp | Câu hỏi | Bằng chứng cần có |
|---|---|---|
| Khóa khai báo | Entity đánh dấu những phần tử nào là key? | Metadata hoặc source được phép đọc |
| Khóa của tập kết quả | Tổ hợp đó có xác định một dòng trong scope và grain đang xét không? | Kiểm trùng, số dòng, quan hệ và hợp đồng provider |
| Khóa tích hợp | Khi ghép nhiều nguồn/client/phiên bản có cần ngữ cảnh ngoài entity không? | Định danh nguồn, mapping và quy tắc hợp nhất |

Trong ABAP CDS view entity, không coi từ khóa `key` như một unique constraint tự sửa dữ liệu của phép join. Thiết kế provider và framework phải bảo đảm khóa phù hợp với kết quả cần dùng. Một khóa khai báo không đủ vẫn có thể tạo nhiều dòng có cùng tổ hợp giá trị; ngược lại, một tập mẫu nhỏ không trùng chưa chứng minh khóa đúng trên mọi trạng thái.

Hãy ghi “không thấy trùng trong mẫu M1 gồm bảy dòng” thay vì “khóa đã đúng trên production”. Muốn chốt cần thêm hợp đồng grain, phạm vi kiểm tra đủ đại diện và xử lý các quan hệ có thể làm tăng dòng.

### 3.2. Duy trì mã như dữ liệu có định dạng

Số chứng từ `0000123456`, dòng `000010`, tài khoản `0000400000` có thể trông như số nhưng là mã nhận diện. Nếu chuyển qua bảng tính rồi để mất số 0 đầu, biên bản không còn là bản sao tin cậy của khóa.

Khi ghi metadata, tách:

- **Tên kỹ thuật:** phần tử dùng trong entity/API đang tra.
- **Nhãn hiển thị:** phụ thuộc ngôn ngữ và ứng dụng.
- **Kiểu và độ dài:** bằng chứng từ metadata, không đoán từ một giá trị.
- **Quy tắc biểu diễn:** định dạng ngoài/ở trong, chuyển đổi hoặc alias nếu thực sự đã xác minh.
- **Ví dụ có kiểm soát:** giữ nguyên chuỗi được phép lưu, không đổi thành số để “dễ đọc”.

Đối với CDS đã tổng hợp theo công ty và kỳ, `AccountingDocument` có thể không còn là một phần tử của đầu ra. Không tự thêm lại khóa dòng để gọi kết quả là “dòng chứng từ”. Phải dùng khóa của chính cấp chi tiết hiện tại và giữ đường truy nguồn riêng.

### 3.3. Thuộc tính dễ vô tình trở thành phần nhân dòng

`ProfitCenterName` là mô tả, không thay thế mã Profit Center. Cùng mã có thể có text theo ngôn ngữ, hiệu lực hoặc ngữ cảnh tổ chức. Nếu preview có hai tên cho một dòng fact, cần xác định có phải do quan hệ text hay dữ liệu thực sự có hai dòng nghiệp vụ.

Không chữa bằng cách xóa key, lấy tên đầu tiên hoặc `DISTINCT` toàn bộ bảng. Trước hết đối chiếu grain, điều kiện ghép, ngôn ngữ và ngày hiệu lực. Khi cần nhiều text, tách tập mô tả khỏi fact tiền hoặc chọn đúng một bản mô tả bằng quy tắc được duyệt.

## 4. Phân loại trường số theo nghĩa và cách tiêu thụ

### 4.1. Một kiểu DEC chưa đủ để gọi là measure cộng được

| Loại thông tin | Cần tra thêm | Lỗi dễ gặp |
|---|---|---|
| Số tiền | Vai trò tiền tệ, trường currency liên kết, dấu, đơn vị hiển thị | Cộng 100 USD vào 100 VND |
| Số lượng | Trường đơn vị, quy tắc dấu, phép đổi đơn vị nếu có | Cộng 10 EA với 3 KG thành “13” |
| Tỷ lệ/giá đơn vị | Tử số, mẫu số, aggregation và trường hợp mẫu bằng 0 | Cộng tỷ lệ hoặc lấy trung bình không trọng số |
| Mã có hình thức số | Kiểu, độ dài, ngữ cảnh khóa | Cộng mã tài khoản, bỏ số 0 đầu |
| Số dư | Mốc thời gian, đầu/cuối kỳ, phép tổng theo chiều thời gian | Cộng các snapshot thành doanh thu tháng |
| Trường tính toán | Công thức, tầng thực thi và điều kiện lọc | Tính lại lần hai hoặc so với raw khác nghĩa |

Nên có một cột **phép toán được chấp nhận** trong danh mục. Ví dụ “SUM theo CompanyCode + CompanyCodeCurrency trong scope RUN-01” rõ hơn “kiểu tiền”. Annotation aggregation cũng phải được đọc trong đúng entity/runtime; không suy một giá trị số luôn được cộng giống nhau ở raw preview và ở analytical query.

### 4.2. Tiền tệ và đơn vị là cặp tham chiếu

Trong ABAP CDS, các amount/quantity field có ngữ nghĩa liên kết tới currency/unit. Khi công cụ cho xem annotation, đọc đường tham chiếu thực tế, không tự ghép cột vì tên “gần giống”. Ví dụ minh họa về hình thức:

```text
AmountInCompanyCodeCurrency -> CompanyCodeCurrency
AmountInTransactionCurrency -> TransactionCurrency
SalesQuantityForDemo        -> SalesUnitForDemo
```

Ba dòng trên là cách ghi hợp đồng trường cho mẫu học tập, không phải cam kết một CDS chuẩn nào đều có đủ các tên đó. Với entity cụ thể, chép tên đúng metadata và ghi rõ trường nào là alias.

Đặc biệt, không tự chia số tiền cho 100 chỉ vì thấy kiểu `CURR`, hoặc nhân 1.000 vì màn hình có nhãn “nghìn”. Phải kiểm kiểu/decimal, tiền tệ, serialization và display scale của đường đang dùng. Trong bài mẫu, số tiền đã được trình bày theo đơn vị tiền tệ kinh doanh đã xác định; không thao tác lên biểu diễn CURR thô.

### 4.3. Dấu ở nguồn và dấu nghiệp vụ cần hai dòng mô tả

Đối với tập dòng doanh thu có quy ước credit âm, một amount signed `−100` có thể được trình bày là doanh thu `+100`. Phiếu trường phải ghi cả amount nguồn và công thức measure, không gọi số âm là lỗi trước khi biết convention.

Nếu chuyển sang SAC với cấu hình xử lý dấu khác, cần trace tiếp tới số hiển thị. Bài này chỉ chốt hợp đồng dữ liệu và expected result; không xác nhận một model/story cụ thể đã có cấu hình đúng. Tương tự, `DebitCreditCode` không phải lệnh tự động đảo dấu lần nữa đối với một amount đã mang dấu.

## 5. Quy trình tra cứu có điểm dừng rõ ràng

```mermaid
flowchart TD
    A["Chốt câu hỏi và phạm vi được phép"] --> B["Ghi hệ thống, release và công cụ"]
    B --> C["Tìm đúng entity và metadata"]
    C --> D["Lập danh mục key, amount, unit, attribute"]
    D --> E["Chốt grain và candidate key"]
    E --> F["Preview bằng tham số và danh tính đã duyệt"]
    F --> G["Kiểm số dòng, tập khóa và nhóm đơn vị"]
    G --> H{"Có thiếu quyền hoặc bằng chứng?"}
    H -->|"Có"| I["Ghi khoảng thiếu, không kết luận quá phạm vi"]
    H -->|"Không"| J["Đối chiếu trường và expected result"]
    J --> K["Bàn giao hồ sơ, điều kiện dùng và ca thử"]
    I --> K
```

**Điểm dừng 1: chưa biết entity.** Không lấy bảng nền gần tên để thay thế rồi gọi đó là kết quả CDS. Ghi đúng đối tượng cần người phụ trách xác nhận.

**Điểm dừng 2: thấy metadata nhưng không được đọc dữ liệu.** Vẫn có thể bàn giao danh mục trường đã quan sát; trạng thái kiểm dữ liệu là chưa thực hiện, không phải PASS và cũng không mặc nhiên FAIL chức năng.

**Điểm dừng 3: preview bị giới hạn.** Không đổi các điều kiện bảo vệ hoặc tăng tải vô hạn. Thiết kế một mẫu có phạm vi nhỏ được duyệt, hoặc nhờ người chịu trách nhiệm chạy kiểm chứng trong môi trường phù hợp.

**Điểm dừng 4: kết quả không khớp hợp đồng.** Giữ bằng chứng và phân loại lỗi trước khi sửa: sai scope, sai grain, thiếu dòng, sai đơn vị, sai dấu hay khác thời điểm. Chưa đổi mapping chỉ để đạt một tổng mong muốn.

## 6. Sản phẩm mẫu: hồ sơ trường cho tập dòng doanh thu

### 6.1. Bối cảnh và giới hạn của mẫu

Đội phân tích cần tìm đủ key, số tiền và thuộc tính để đối chiếu doanh thu từ S/4HANA sang một mô hình dữ liệu. Trong môi trường học tập, người quản trị cung cấp entity giả định `ZL_TRAIN_REV_ITEM`; **đây là tên minh họa, không phải một CDS chuẩn SAP đã được xác nhận tồn tại hoặc phát hành**.

Mẫu đại diện cho các **dòng doanh thu được chọn từ chứng từ kế toán**, không phải toàn bộ các dòng cân bằng của từng bút toán. Không kiểm “tổng toàn bảng phải bằng 0” cho riêng tập REV này. Các số lượng trong mẫu là trường học tập đã có mapping độc lập, không suy rằng mọi amount doanh thu FI đều có một quantity cùng nghĩa.

Phạm vi kiểm chứng RUN-01: nguồn `S4P`, client `100`, company `1000` và `2000`, fiscal year `2026`, ledger `0L`, account group `REV`, Posting Date tháng 11/2026. Người thử `U-AB` được phép đọc cả hai công ty trong scope. Mọi số tiền dưới đây là dữ liệu giả định đã được trình bày đúng đơn vị, không lấy từ khách hàng thật.

### 6.2. Mẫu dữ liệu đầu vào

Các dòng có năm khác vẫn ghi trong bảng để kiểm khả năng phân biệt khóa; chúng không thuộc RUN-01. `Doc` là mã Accounting Document, `Item` là dòng theo ledger trong hợp đồng giả định. Các trường source/client có thể là ngữ cảnh tích hợp ngoài entity trên hệ thực; không bắt buộc CDS chuẩn phải expose trực tiếp chúng.

| Dòng | Source/client | Company | Year | Doc/Item | Company amount, VND signed | Transaction amount | Quantity đã chuẩn hóa |
|---|---|---|---|---|---:|---:|---:|
| R1 | S4P/100 | 1000 | 2026 | 0000123456/000010 | −100.000.000 | −100.000.000 VND | +10 EA |
| R2 | S4P/100 | 1000 | 2026 | 0000123456/000020 | −50.000.000 | −50.000.000 VND | +5 EA |
| R3 | S4P/100 | 1000 | 2026 | 0000123457/000010 | +100.000.000 | +100.000.000 VND | −10 EA |
| R4 | S4P/100 | 1000 | 2026 | 0000123458/000010 | −90.000.000 | −90.000.000 VND | +9 EA |
| R5 | S4P/100 | 2000 | 2026 | 0000123456/000010 | −80.000.000 | −80.000.000 VND | +8 EA |
| R6 | S4Q/100 | 1000 | 2026 | 0000123456/000010 | −70.000.000 | −70.000.000 VND | +7 EA |
| R7 | S4P/200 | 1000 | 2026 | 0000123456/000010 | −30.000.000 | −30.000.000 VND | +3 EA |
| R8 | S4P/100 | 1000 | 2025 | 0000123456/000010 | −20.000.000 | −20.000.000 VND | +2 EA |
| R9 | S4P/100 | 1000 | 2026 | 0000123459/000010 | −2.500.000 | −100 USD | +2 EA |
| R10 | S4P/100 | 2000 | 2026 | 0000123460/000010 | −5.000.000 | −5.000.000 VND | +3 KG |

Trong fixture, mọi dòng thuộc ledger `0L` và nhóm tài khoản `REV`. R1–R7, R9 và R10 có Posting Date `2026-11-15`; riêng R8 có Posting Date `2025-11-15`. Như vậy R8 không thuộc năm và khoảng ngày của RUN-01.

R3 đảo tác động của R1 trong cùng kỳ. R4 là dòng thay thế đã có chứng từ và danh tính riêng. Không xóa R1/R3 vì net bằng 0. Với R9, tỷ giá giả định của mẫu đã tạo company amount tương ứng; không tính lại quy đổi nếu đang kiểm trường company amount. R10 giữ riêng đơn vị KG.

### 6.3. Danh mục trường đã tra

Bảng là đầu ra mẫu của buổi tra cứu đối với entity giả định. Kiểu/độ dài minh họa chỉ thuộc hợp đồng của mẫu, phải thay bằng metadata thật khi triển khai.

| Trường hoặc ngữ cảnh | Kiểu minh họa | Vai trò | Điều kiện dùng |
|---|---|---|---|
| SourceSystem | Chuỗi định danh nguồn | Provenance/khóa tích hợp | Không bỏ khi hợp nhất S4P và S4Q |
| Client | Chuỗi 3 ký tự | Ngữ cảnh dữ liệu | Nếu không expose, giữ trong hồ sơ nguồn được xác nhận |
| CompanyCode | CHAR 4 | Key của scope dòng | Dùng giá trị fact, không lấy text để suy công ty |
| FiscalYear | NUMC 4 | Key/ngữ cảnh năm | Là năm của đối tượng kế toán, không suy từ năm chạy preview |
| Ledger | CHAR 2 | Key/ngữ cảnh ledger | RUN-01 cố định 0L; không cộng ledger khác |
| AccountingDocument | CHAR 10 | Phần khóa | Giữ đủ số 0 đầu; một mã không đủ nhận diện toàn dòng |
| LedgerGLLineItem | NUMC 6 | Phần khóa theo grain mẫu | R1 và R2 khác item; không gộp trước khi đối chiếu |
| PostingDate | DATS | Thuộc tính lọc thời gian | Chọn tháng 11 theo trường này, không thay Document Date |
| GLAccount | CHAR 10 | Thuộc tính/phạm vi tài khoản | Nhóm REV do chủ chỉ tiêu xác nhận |
| AmountInCompanyCodeCurrency | Decimal signed | Số tiền nguồn | SUM theo CompanyCodeCurrency, đúng ledger/phạm vi |
| CompanyCodeCurrency | CUKY | Currency của amount công ty | RUN-01 của mẫu toàn VND, không suy toàn hệ chỉ có VND |
| AmountInTransactionCurrency | Decimal signed | Số tiền giao dịch | SUM riêng từng TransactionCurrency |
| TransactionCurrency | CUKY | Currency của amount giao dịch | Giữ USD và VND thành hai nhóm |
| SalesQuantityForDemo | Decimal có dấu riêng | Quantity học tập | Tổng riêng SalesUnitForDemo, không áp quy tắc dấu amount |
| SalesUnitForDemo | UNIT | Đơn vị quantity | EA và KG không cộng chung |
| ProfitCenter | Mã giữ nguyên dạng | Thuộc tính phân tích | Mẫu dùng PC01 cho 1000, PC02 cho 2000 |
| ProfitCenterName | Text theo ngôn ngữ/hiệu lực | Thuộc tính mô tả | Chỉ ghép bản VI đúng điều kiện mẫu, không tham gia khóa fact |

Candidate key của tập dòng mẫu là `(SourceSystem, Client, CompanyCode, FiscalYear, Ledger, AccountingDocument, LedgerGLLineItem)`. Đây là kết luận của hợp đồng mẫu, không phải danh sách khóa áp dụng cho mọi billing view, mọi journal query hay mọi entity có chữ `Item`.

### 6.4. Tính kết quả kiểm soát độc lập

RUN-01 lấy bảy dòng: R1, R2, R3, R4, R5, R9, R10. R6/R7/R8 bị loại theo source/client/year, không phải do amount âm.

```text
Company 1000, signed VND = −100 −50 +100 −90 −2,5 = −142,5 triệu
Company 2000, signed VND = −80 −5                 = −85 triệu
Toàn RUN-01, signed VND       = −227,5 triệu
Doanh thu trình bày       = −1 × signed amount    = +227,5 triệu VND

Amount giao dịch: VND = −225.000.000; USD = −100
Quantity theo unit: EA = 10 +5 −10 +9 +8 +2 = 24; KG = 3
```

Không gọi `−225.000.100` là tổng giao dịch hợp lệ vì đã cộng số thuộc hai currency. Không gọi 27 là tổng quantity có nghĩa vì nó trộn EA và KG. Nếu cần một đồng tiền đích hoặc một đơn vị thống nhất, đó là hợp đồng chuyển đổi riêng với tỷ giá/hệ số, ngày, đơn vị đích và ngoại lệ đã được chấp nhận.

### 6.5. Hồ sơ bàn giao hoàn chỉnh

```yaml
inspection_id: FIELD-R1
object_name: ZL_TRAIN_REV_ITEM
object_kind: synthetic_learning_entity
system_context:
  source_system: S4P
  client: '100'
  edition_release: 'Giả định TEST-P; phải điền từ kiểm kê thật trước triển khai'
execution:
  user: U-AB
  company_codes: ['1000', '2000']
  fiscal_year: '2026'
  ledger: '0L'
  account_scope: REV
  date_role: PostingDate
  date_from: '2026-11-01'
  date_to: '2026-11-30'
  preview_limit: 100
  all_matching_rows_confirmed: true
key_contract:
  grain: 'Một dòng doanh thu theo ledger, không phải header hoặc tất cả dòng journal'
  tuple: [SourceSystem, Client, CompanyCode, FiscalYear, Ledger, AccountingDocument, LedgerGLLineItem]
measures:
  company_amount:
    field: AmountInCompanyCodeCurrency
    currency_field: CompanyCodeCurrency
    sign: source_signed
  revenue:
    formula: '-1 * AmountInCompanyCodeCurrency'
    scope: 'Chỉ nhóm REV trong mẫu'
  quantity:
    field: SalesQuantityForDemo
    unit_field: SalesUnitForDemo
    sign: independently_normalized_quantity
expected:
  rows: 7
  distinct_keys: 7
  signed_company_amount_vnd:
    '1000': -142500000
    '2000': -85000000
    total: -227500000
  revenue_vnd: 227500000
  transaction_amount: {VND: -225000000, USD: -100}
  quantity: {EA: 24, KG: 3}
text_rule:
  language: VI
  validity: 'Đúng ngày và phạm vi mã đã chốt trong mẫu'
  max_text_matches_per_fact: 1
outcome: 'Đủ cho bộ fixture; chưa phải xác nhận metadata hoặc dữ liệu tenant thật'
```

`all_matching_rows_confirmed: true` chỉ hợp lệ trong fixture đã biết bảy dòng. Khi dùng trên tenant thật, phải có bằng chứng tương ứng; không chép nguyên trạng thái này vào một biên bản còn bị giới hạn preview.

### 6.6. Ba quyết định thiết kế và các ngoại lệ

1. **Giữ cả candidate key và ngữ cảnh nguồn.** R1/R2 bắt lỗi thiếu item; R1/R5 bắt thiếu công ty; R6/R7/R8 buộc người học xét nguồn/client/năm. Nếu chỉ thử một chứng từ đơn dòng, khóa sai vẫn có thể trông duy nhất.
2. **Đưa currency/unit vào danh mục thay vì chú thích cuối báo cáo.** R9 làm amount giao dịch không cộng chung được; R10 buộc kiểm quantity theo unit. Cột số có kiểu đúng vẫn có thể cho một tổng vô nghĩa nếu bỏ trường tham chiếu.
3. **Giữ cặp đảo net-zero trong đối chiếu.** Nếu target bỏ R1 và R3, còn năm khóa, doanh thu vẫn 227,5; EA cũng vẫn 24. Tổng đúng và quantity đúng không đủ, phải so tập khóa và lịch sử của cùng scope.

| Nhánh thử độc lập | Kết quả hoặc dấu hiệu | Kết luận đúng |
|---|---|---|
| Preview giới hạn 5, mẫu sắp R1–R5 trước | Chỉ thấy năm dòng, doanh thu 220 triệu; R9/R10 chưa có | Chưa đủ kết luận toàn scope, không sửa công thức thành 220 |
| Text PC01/PC02 đều có VI và EN, ghép cả hai | Bảy fact thành 14 dòng; doanh thu 455 triệu | Sửa scope/quan hệ text trước khi cộng |
| Bỏ R1 và R3 | Năm dòng, tổng 227,5 vẫn đúng | FAIL tập khóa và bằng chứng đảo |
| Dùng U-A chỉ có công ty 1000 | Năm dòng, signed −142,5, doanh thu 142,5 | So với reference A, không so tổng U-AB |
| U-0 không có phạm vi dữ liệu | Không được lộ bảy dòng hoặc tổng 227,5 | Không suy “doanh thu thật bằng 0” |
| Metadata có key nhưng provider tạo trùng | Số dòng lớn hơn số tổ hợp key | Ghi blocker grain/provider; không tự khử bản ghi |

Các nhánh trên là ca thử riêng. Không ghép lỗi text, giới hạn preview và đổi quyền vào một lần chạy rồi suy nguyên nhân từ chênh lệch tổng duy nhất.

## 7. Chuyển hồ sơ sang Datasphere, BW/4HANA và SAC

Ở bước tích hợp, trường đã được tra là **đầu vào cho thiết kế**, chưa chứng minh mọi khả năng tiêu thụ đã sẵn sàng.

| Lớp nhận | Thông tin cần giữ | Kiểm lại trước khi dùng |
|---|---|---|
| CDS/provider | Danh tính, grain, key, amount/unit, capability | Đúng mục đích đọc/phân tích/extraction và release |
| Datasphere | Mapping nguyên tên/alias, source/client, currency/unit | Không làm tăng dòng khi join text/master; quyền đường tiêu thụ |
| BW/4HANA | Quy tắc key và đặc tính, amount/unit, thời gian | Điều kiện load, cách cập nhật, phép aggregate và đối soát |
| SAC | Business measure, quy tắc dấu, currency/unit và phạm vi user | Kết quả hiển thị không đổi nghĩa hoặc lộ phạm vi khác |

Đừng biến một cột `key` ở preview thành quyết định upsert của một pipeline mà chưa đọc hợp đồng extraction/update. Không chọn một provider cho replication chỉ vì dữ liệu đọc trực tiếp đã đúng trong mẫu. Khi có alias ở từng lớp, lập mapping `field_source -> field_target -> measure_display` để người nhận truy ngược được.

Có thể dùng truy vấn profiling minh họa trên **bảng fixture đã được chuẩn bị hợp lệ**, không chạy tùy tiện lên bảng production hay dùng để vượt qua công cụ được cấp:

```sql
-- Sơ đồ truy vấn trên fixture_rev đã lọc đúng scope RUN-01.
-- Cú pháp minh họa; điều chỉnh cho hệ quản trị được phép sử dụng.
SELECT CompanyCode, CompanyCodeCurrency,
       COUNT(*) AS row_count,
       SUM(AmountInCompanyCodeCurrency) AS signed_amount
FROM fixture_rev
GROUP BY CompanyCode, CompanyCodeCurrency;

-- Phát hiện các tuple lặp; kết quả rỗng chỉ chứng minh tập đã kiểm.
SELECT SourceSystem, Client, CompanyCode, FiscalYear, Ledger,
       AccountingDocument, LedgerGLLineItem, COUNT(*) AS copies
FROM fixture_rev
GROUP BY SourceSystem, Client, CompanyCode, FiscalYear, Ledger,
         AccountingDocument, LedgerGLLineItem
HAVING COUNT(*) > 1;
```

Ngoài số dòng, phải lưu tập khóa hoặc bằng chứng anti-join tương đương khi được phép. Hai bản cùng có bảy dòng vẫn có thể chứa một khóa thiếu và một khóa thừa. Không đưa raw data ra kênh chia sẻ rộng hơn phạm vi đã được duyệt chỉ để tiện so sánh.

## 8. Lỗi thường gặp và cách sửa

| Sai sót/biểu hiện | Hệ quả thực tế | Cách sửa có thể kiểm chứng |
|---|---|---|
| Gọi nhãn “Document” là khóa duy nhất | Gộp R1/R2 hoặc lẫn R5/R6/R7/R8 | Ghi tuple đúng object/grain và provenance; thử các dòng cố tình va mã |
| Cho rằng key metadata bảo đảm không trùng | Bản join lỗi vẫn vào target với nhiều dòng một key | So COUNT dòng, COUNT tuple và provider contract; xử lý nguyên nhân |
| Dùng amount công ty với TransactionCurrency | Trường số và đơn vị đi sai cặp, tổng USD/VND không giải thích được | Đọc reference annotation và trace từng dòng R9 qua hai vai trò tiền |
| Cộng mọi cột kiểu số | Trộn currency, unit hoặc cộng tỷ lệ | Ghi phép aggregate theo từng nhóm đơn vị và quy tắc chỉ tiêu |
| Dùng ProfitCenterName thay mã | Đổi ngôn ngữ hoặc text làm biến khóa/phân nhóm | Giữ mã/ngữ cảnh làm danh tính; text là thuộc tính có điều kiện |
| Coi năm chạy preview là năm chứng từ | R8 được gộp vào 2026 hoặc mất dòng khác kỳ | Dùng field năm đúng object và lịch tài chính đã xác minh |
| Chỉ xem năm dòng đầu rồi chốt tổng 220 | Đánh mất R9/R10 và đánh giá sai độ đầy đủ | Ghi limit, scope và số dòng kỳ vọng; kiểm phần còn lại qua cách được phép |
| Đảo dấu theo Debit/Credit trên amount đã signed | Doanh thu hoặc reversal bị đổi dấu hai lần | Ghi hợp đồng dấu nguồn→measure, kiểm riêng R1 và R3 |
| Cắt bớt quyền hoặc lọc để làm hai tổng bằng nhau | Che lỗi quyền/phạm vi và phá hợp đồng đối chiếu | So mỗi user với reference được phép của chính user đó |
| Bỏ cặp +100/−100 vì net 0 | Tổng vẫn đúng nhưng mất chứng từ giải thích | Kiểm tập khóa, số dòng và quan hệ đảo; giữ cả hai tác động |

## 9. Bài thực hành

Các bài độc lập. Dữ liệu là fixture học tập, không yêu cầu truy cập thêm một tenant hoặc xin quyền rộng hơn.

### Bài 1. Tạo phiếu trường không dựa vào nhãn

Một màn hình được phép xem cho biết entity giả định `ZL_LAB_F1` có `CompanyCode` CHAR4, `Doc` CHAR10, `Item` NUMC6; `AmtCompany` decimal tham chiếu `CcyCompany`; `AmtTransaction` decimal tham chiếu `CcyTransaction`; `Qty` decimal tham chiếu `Unit`; `Name` là text theo ngôn ngữ. Có hai dòng cùng Company/Doc, khác Item, và Doc giống nhau xuất hiện ở hai source.

Hãy bàn giao bảng tối thiểu sáu dòng mô tả field/group, vai trò, điều cần giữ và bằng chứng còn thiếu. Đề xuất candidate key trong phạm vi đã biết, đồng thời nêu điều chưa thể kết luận về key khai báo và mục đích extraction.

### Bài 2. Kiểm tra tiền và đơn vị trước tổng hợp

Ba dòng được phép xem có company amount lần lượt `−2.500.000 VND`, `−5.000.000 VND`, `+1.000.000 VND`. Transaction amount tương ứng `−100 USD`, `−5.000.000 VND`, `+40 USD`. Quantity là `2 EA`, `3 KG`, `−1 EA`. Quy tắc doanh thu của bài là âm của company amount.

Tính signed company amount, doanh thu, tổng transaction theo currency và quantity theo unit. Chỉ ra hai kết quả “tổng toàn cột” không hợp lệ và dữ kiện còn cần nếu muốn đổi quantity về một unit chung.

### Bài 3. Tổng đúng nhưng danh mục khóa sai

Dùng baseline RUN-01 của case: bảy khóa, doanh thu 227,5 triệu VND. Target T1 bỏ R1/R3. Target T2 có đủ bảy fact nhưng ghép hai text VI/EN cho mỗi fact. U-A chạy một target đúng, chỉ có công ty 1000.

Lập bảng gồm T1, T2 và U-A với số dòng dự kiến, doanh thu, phạm vi tham chiếu, kết luận và phép kiểm quyết định. Không lấy kết quả U-A để kết luận thiếu dữ liệu toàn hệ.

### Bài 4. Bàn giao khi chỉ được đọc metadata

Bạn tìm thấy metadata cho entity E trong công cụ được cấp. Key được đánh dấu là `CompanyCode, Doc, Item`; currency reference của amount đã đọc được. Nút preview trả lỗi không được phép. Nhóm triển khai hỏi “có thể dùng E để nạp incremental và lên dashboard tổng doanh thu không?”. Chưa có bằng chứng release/capability, delta, scope quyền hay dữ liệu mẫu.

Viết biên bản tám mục: dữ kiện đã biết, trạng thái kiểm dữ liệu, ba nhóm bằng chứng cần chủ sở hữu cung cấp, phạm vi cho phép của công việc tiếp theo, điều kiện nghiệm thu và điều không được tự làm. Tránh kết luận rằng lỗi quyền chứng minh E không có dữ liệu.

## 10. Câu hỏi tự kiểm tra

1. Vì sao dấu key trong metadata và việc không thấy trùng trong mười dòng preview vẫn chưa đủ để chốt một key tích hợp?
2. Một amount là DEC và có nhãn “Net Amount”. Cần biết thêm gì trước khi SUM?
3. Nếu cùng field kỹ thuật có nhãn tiếng Việt và tiếng Anh khác nhau, nhãn nào nên dùng làm mapping key?
4. Vì sao tập REV không cần cộng mọi dòng của cả chứng từ vào measure chỉ để có tổng journal bằng 0?
5. Khi U-A thấy ít dòng hơn U-AB, cần loại trừ các khả năng nào trước khi báo pipeline mất dữ liệu?

## 11. Đáp án gợi ý

<details>
<summary>Mở đáp án Bài thực hành</summary>

**Bài 1.** Một bảng bàn giao khả dụng:

| Field/group | Vai trò | Giữ trong hợp đồng | Còn cần xác minh |
|---|---|---|---|
| Source + CompanyCode + Doc + Item | Candidate key có provenance | Source không được mất; Doc/Item giữ chuỗi và số 0 đầu | Client/năm/ledger hoặc thành phần khác theo object; grain đầy đủ |
| Các key được metadata đánh dấu | Khóa khai báo | Chép đúng marker, không tự suy từ tên | Có đúng cùng tuple với candidate hay không |
| AmtCompany + CcyCompany | Amount/currency công ty | Mapping thành cặp | Signed, decimal, scope và aggregation |
| AmtTransaction + CcyTransaction | Amount/currency giao dịch | Không dùng CcyCompany thay thế | Currency khác nhau, quy đổi nếu yêu cầu |
| Qty + Unit | Quantity/unit | Tổng theo từng Unit | Quy tắc dấu và chuyển đổi đơn vị |
| Name + điều kiện ngôn ngữ | Thuộc tính mô tả | Tách khỏi identity fact | Điều kiện hiệu lực và số đối tác phù hợp |

Candidate hiện tại là source/company/doc/item nhưng còn tạm thời. Dữ liệu cho thấy phải có Item và Source; không chứng minh các thành phần đó đã đủ cho mọi năm/client. Không có dữ kiện về key khai báo hoặc extraction, nên ghi “chưa xác minh”, không đánh dấu được dùng incremental.

**Bài 2.** Signed company amount là `−2,5 −5 +1 = −6,5 triệu VND`; doanh thu `+6,5 triệu VND`. Transaction: USD=`−100 +40 = −60`; VND=`−5.000.000`. Quantity: EA=`2 −1 =1`; KG=`3`. Các tổng trộn `−5.000.060` hoặc quantity 4 không có một đơn vị hợp lệ. Muốn đổi unit cần biết đại lượng có tương thích, material/context, hệ số, unit đích và quy tắc/ngày hiệu lực; không tự đổi KG sang EA bằng một hằng số chung.

**Bài 3.**

| Kết quả | Dòng | Doanh thu, triệu VND | Reference | Kết luận/phép kiểm quyết định |
|---|---:|---:|---|---|
| T1 bỏ R1/R3 | 5 | 227,5 | RUN-01 toàn scope, 7 khóa | FAIL: thiếu hai khóa dù amount và quantity net có thể giữ nguyên |
| T2 ghép cả VI/EN | 14 | 455 | Bảy fact, mỗi fact chỉ một text hợp lệ | FAIL: số đối tác 2/key; kiểm language/validity/cardinality |
| U-A trên target đúng | 5 | 142,5 | Chỉ R1/R2/R3/R4/R9 của công ty 1000 | PASS có điều kiện theo quyền A; không so với tổng 227,5 của U-AB |

Phải giữ bộ chọn source/client/năm/ledger và mốc dữ liệu giống nhau trước khi so. Việc U-A không được thấy công ty 2000 là kết quả quyền kỳ vọng, không phải mặc nhiên một lệnh nạp thất bại.

**Bài 4.** Biên bản mẫu gồm tám mục:

1. **Đã biết:** entry E tồn tại qua đường tra hiện tại; marker key và currency reference đã ghi bằng chứng. Chưa xác nhận tính duy nhất ở runtime.
2. **Trạng thái kiểm dữ liệu:** chưa thực hiện do thiếu quyền preview; không có kết quả tổng hay kết luận dữ liệu rỗng.
3. **Bằng chứng về mục đích dùng:** chủ provider xác nhận edition/release, release state và capability cho đúng đường sử dụng, không chỉ tên E.
4. **Bằng chứng về incremental:** chủ luồng cung cấp điều kiện source/connector, initial/delta/update/delete và key/update contract tương ứng. Không suy từ khả năng đọc hiện tại.
5. **Bằng chứng dữ liệu/quyền:** người được giao cung cấp mẫu scope nhỏ được duyệt, tham số, limit, số dòng/key, amount/unit, account/date và kết quả theo user đại diện.
6. **Việc tiếp theo được phép:** hoàn thiện phiếu metadata, chuyển câu hỏi cụ thể cho chủ sở hữu và thiết kế expected của fixture; giữ nội dung chưa biết có nhãn.
7. **Điều kiện nghiệm thu:** khớp grain/key, đúng amount/currency/sign, đối chiếu theo công ty và quyền, không nhân dòng; có bằng chứng riêng cho incremental nếu yêu cầu đó còn giữ.
8. **Không tự làm:** không đổi role/DCL, dùng tài khoản rộng hơn, chạy đường đọc vòng qua kiểm soát, tạo extraction hay công bố dashboard chỉ dựa trên metadata.

Cổng chấp nhận trong mục 7 cần có kết quả kiểm được, không chỉ một chữ ký chung:

| Ca thử được giao sau khi có quyền/bằng chứng | Kết quả kỳ vọng và điều kiện chặn | Người cung cấp/xác nhận |
|---|---|---|
| Đối chiếu key khai báo với mẫu nhỏ đã duyệt, có chứng từ trùng Doc nhưng khác source hoặc Item | Giữ riêng các tuple khác nhau; ghi số dòng và tập khóa. Nếu thiếu client/năm/ledger cần thiết hoặc provider tạo trùng, chưa chốt khóa tích hợp | Chủ provider và người kiểm dữ liệu được cấp quyền |
| Kiểm amount cùng currency reference, dấu và grain trên mẫu có dòng thường và dòng đảo | Tính tay từng tác động rồi đối chiếu; chỉ cộng cùng currency hoặc theo quy tắc quy đổi được duyệt. Chưa có mẫu thì trạng thái vẫn là chưa kiểm, không bịa expected bằng số | Chủ chỉ tiêu và người phụ trách mapping |
| Chạy cùng điều kiện bằng tài khoản chỉ được công ty A và tài khoản không có phạm vi | Chỉ A đối chiếu với reference A; tài khoản không có phạm vi không lộ chi tiết/tổng bị bảo vệ. Không dùng kết quả rỗng của nó làm bằng chứng doanh thu toàn hệ bằng 0 | Chủ phân quyền và người nghiệm thu |
| Đánh giá yêu cầu incremental riêng với yêu cầu dashboard | Chỉ mở gate incremental khi có hợp đồng và bằng chứng initial/change/update/delete, key, connector tương ứng; PASS kiểm đọc/hiển thị không thay PASS incremental | Chủ luồng tích hợp và chủ provider |

</details>

<details>
<summary>Mở đáp án Câu hỏi tự kiểm tra</summary>

1. Marker mô tả hợp đồng entity, còn mẫu nhỏ chỉ phủ một số trạng thái. Tích hợp nhiều nguồn/client/năm và các join có thể tạo va chạm chưa xuất hiện trong mười dòng; cần grain/provider và provenance.
2. Cần vai trò tiền tệ, currency reference, dấu, đơn vị/scale, grain, phạm vi và phép aggregation. Nhãn và kiểu không chứa đủ các thông tin đó.
3. Dùng tên kỹ thuật trong đúng entity/context làm mapping, giữ nhãn như thuộc tính mô tả. Đổi ngôn ngữ không được làm đổi danh tính field hoặc fact.
4. Measure doanh thu chọn đúng nhóm dòng và convention của nó. Cộng cả dòng đối ứng làm journal cân bằng về 0 nhưng không trả lời doanh thu; muốn kiểm cân bằng là một phép kiểm khác trên tập journal đầy đủ.
5. Kiểm scope quyền, user thực thi, tham số/filter, limit/paging, thời điểm và grain/runtime. Chỉ khi so cùng hợp đồng có reference tương ứng mới kết luận dòng bị mất.

</details>

## 12. Checklist nghiệm thu hồ sơ tra trường

- [ ] Ghi tên kỹ thuật entity, hệ thống và edition/release, không chỉ tên tab hoặc nhãn dịch.
- [ ] Đường công cụ và danh tính thực thi đúng quyền được giao, không có bước vòng qua kiểm soát.
- [ ] Có mô tả grain và phân biệt header, item, ledger line hoặc grouped result.
- [ ] Key khai báo, candidate key kiểm chứng và provenance được ghi thành các thông tin riêng.
- [ ] Mã chứng từ/item/tài khoản được giữ nguyên dạng, kể cả số 0 đầu cần thiết.
- [ ] Amount có đúng currency reference, quantity có đúng unit reference; không cộng trộn đơn vị.
- [ ] Đã nêu quy tắc dấu và công thức measure, kiểm riêng dòng thường và dòng đảo.
- [ ] Text và thuộc tính có điều kiện ngôn ngữ/hiệu lực, không làm thay đổi số fact hoặc số tiền.
- [ ] Phiếu preview ghi tham số, filter, limit và mốc dữ liệu; không dùng mẫu cắt cụt để chốt toàn scope.
- [ ] Đối chiếu số dòng, tập khóa và subtotal theo cùng quyền; cặp đảo net-zero không bị mất.
- [ ] Phần chưa được phép đọc hoặc chưa có bằng chứng có trạng thái rõ, không được ghi PASS giả.
- [ ] Hồ sơ bàn giao gồm nguồn bằng chứng, người xác nhận, điều kiện dùng và ca thử để chạy lại.

## 13. Ghi nhớ

Tra trường là bước thu thập bằng chứng để giảm suy đoán ở các lớp sau. Một hồ sơ tốt cho phép người khác trả lời được: “đang đọc object nào, một dòng là gì, khóa giữ được danh tính nào, số tiền/số lượng có nghĩa gì, và kết luận đúng trong phạm vi nào?”. Khả năng đọc metadata, tính đúng dữ liệu và quyền sử dụng cho extraction là các cổng phải kiểm chứng riêng.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu SAP chính thức đã tra để kiểm các phát biểu nền tảng. Chọn lại product/version đúng hệ triển khai; ví dụ trong bài là fixture học tập, không phải kết quả chạy trên một tenant SAP thật.

1. [SAP S/4HANA Cloud Public Edition — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): tra khả năng tìm CDS, xem field, dimension/measure, annotation và supported capabilities trong đường key-user phù hợp.
2. [SAP ADT — Code Element Information for Data Definitions](https://help.sap.com/docs/ABAP_PLATFORM_NEW/c238d694b825421f940829321ffa326a/a6806a675d514a2089770bf5f5c0fd59.html): xem thông tin phần tử, tham số và kiểu trong ngữ cảnh CDS của ADT khi người dùng được cấp công cụ này.
3. [SAP ABAP CDS Development Tools — Previewing Data Records](https://help.sap.com/docs/ABAP_PLATFORM_NEW/f2e545608079437ab165c105649b89db/4ed2e8816e391014adc9fffe4e204223.html): tra việc preview result set, tham số và khả năng dữ liệu bị giới hạn bởi access control.
4. [SAP ABAP Keyword Documentation — CDS View Entity, SELECT, element](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-select-element): kiểm ngữ nghĩa phần tử key và trách nhiệm thiết kế khóa phù hợp với tập kết quả, thay vì coi marker là unique constraint của mọi join.
5. [SAP ABAP Keyword Documentation — CDS amount field](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-amount-field): tra ngữ nghĩa amount, currency reference và khác biệt cần chú ý khi diễn giải số tiền.
6. [SAP ABAP Keyword Documentation — CDS quantity field](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-quantity-field): tra quan hệ quantity với unit key; áp dụng đúng ngữ cảnh phiên bản và kiểu của entity.
7. [SAP — ABAP Development User Guide, Data Preview, 2020 FPS00, trang 76](https://help.sap.com/doc/d3430e8838ce41d9ab8a475eacbb022e/2020%20FPS00/en-US/abap_dev_user_guide_EN.pdf#page=76): tra result-set size và phân biệt filter truy vấn với local filter trên tập đã lấy. Đây là tài liệu của phiên bản nêu trong tên nguồn; kiểm lại giới hạn và giao diện ở release đang dùng, không áp mức mặc định của tài liệu này cho mọi hệ.
8. [SAP ABAP Keyword Documentation — ABAP CDS Access Control](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control): tra khái niệm DCL và phạm vi kiểm soát truy cập; bài không yêu cầu thay hoặc vô hiệu hóa các cơ chế đó.
9. [SAP — Displaying (Custom) CDS View Content](https://help.sap.com/docs/ABAP_PLATFORM_BW4HANA/9a281eac983f4f688d0deedc96b3c61c/2c2abfabb27c4f7ea3bc071c6daccdd0.html): tra phạm vi màn hình raw line-item preview của Custom CDS Views và phân biệt với hành vi tổng hợp ở đường tiêu thụ.
