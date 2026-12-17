# Chốt cấp chi tiết của hóa đơn, dòng hàng và hạch toán

> Trước khi chọn trường hay viết phép nối, hãy hoàn thành câu “một dòng dữ liệu đại diện cho điều gì”. Đầu hóa đơn, dòng hàng và dòng hạch toán trả lời những câu hỏi khác nhau; nối được chúng không có nghĩa là mọi số tiền trên kết quả đều được cộng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phát biểu cấp chi tiết của ba tập dữ liệu hóa đơn, dòng hàng và hạch toán bằng khóa, phạm vi và thời điểm cụ thể.
- Phân loại chỉ tiêu được cộng ở cấp nào, gồm số hóa đơn, giá trị thuần, thuế, phải thu và số tiền hạch toán có dấu.
- Dự đoán số dòng và số tiền bị nhân khi nối hai tập dữ liệu cùng có nhiều dòng cho một chứng từ.
- Thiết kế bảng kiểm đối soát cùng cấp chi tiết, cùng phạm vi tiền tệ và sổ cái trước khi đưa lên SAP Analytics Cloud.
- Xử lý trường hợp không có ánh xạ đủ tin cậy giữa dòng hàng và dòng hạch toán mà không tự chia tiền hoặc gán sản phẩm.

## 1. Chốt phạm vi của từ “hóa đơn”

Trong bài này, “hóa đơn” là chứng từ lập hóa đơn bán hàng trong ngữ cảnh Sales and Distribution của SAP S/4HANA. Không mặc nhiên áp dụng cấu trúc của nó cho hóa đơn nhà cung cấp, chứng từ thuế điện tử, invoice list hoặc mọi chứng từ có chữ invoice trong hệ thống.

Theo tài liệu SAP, một billing document có phần đầu và các dòng hàng; khi chuyển thông tin sang kế toán tài chính có thể tạo journal entry. Trạng thái chuyển kế toán và loại chứng từ phải được kiểm tra, không suy “đã có billing document” thành “đã có hạch toán”. Xem [Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7269b753128eb44ce10000000a174cb4.html) và [Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).

Ba yêu cầu sau không tương đương:

| Câu hỏi | Đối tượng phải giữ | Ví dụ đầu ra |
|---|---|---|
| Có bao nhiêu hóa đơn đã lập? | Chứng từ đầu hóa đơn đủ điều kiện | 2 hóa đơn |
| Đã bán sản phẩm nào, bao nhiêu và giá trị thuần bao nhiêu? | Dòng hàng với sản phẩm và đơn vị | 16 EA P1, 14 EA P2 |
| Kế toán đã ghi bao nhiêu doanh thu và phải thu? | Các dòng hạch toán đúng loại tài khoản, sổ và kỳ | Doanh thu 300; phải thu phát sinh 330 |

Số tiền trong bài tính bằng **triệu VND**, trừ khi ghi khác. Dữ liệu và mã chứng từ là giả lập phục vụ học tập. Thuế 10% là giả định tính toán của case, không phải hướng dẫn thuế hay cam kết cấu hình SAP.

## 2. Cấp chi tiết là một hợp đồng, không chỉ là danh sách cột

Cấp chi tiết, hay grain, mô tả **ý nghĩa của một dòng và điều kiện để hai dòng được xem là cùng một quan sát**. Một phát biểu đầy đủ nên có:

1. Đối tượng nghiệp vụ: đầu chứng từ, item, journal line hoặc số tổng đã được nhóm.
2. Không gian định danh: hệ thống nguồn và tenant/client hay phạm vi tương đương đã xác minh.
3. Khóa trong nguồn: đủ thành phần của đúng CDS/API/bảng được dùng.
4. Phạm vi phân tích: công ty, sổ cái, actual/plan và loại tiền, nếu có.
5. Ý nghĩa thời gian: trạng thái hiện hành, bản chốt tại mốc nào hoặc một sự kiện thay đổi.

Ví dụ đúng: “Một dòng là một item của billing document trong hệ thống S1 ở trạng thái hiện hành, phân biệt bởi SourceSystem, BillingDocument và BillingDocumentItem; số lượng và giá trị được đọc theo đơn vị/tiền tệ đi kèm.”

Ví dụ chưa đủ: “Một dòng là một hóa đơn có thêm tên hàng.” Câu này không cho biết một hóa đơn hai sản phẩm xuất hiện một hay hai lần, cũng không xác định số tiền đầu hóa đơn còn được cộng hay không.

### 2.1. Ba grain cần giữ riêng

| Tập dữ liệu | Một dòng đại diện cho | Khóa/định danh cần xác minh | Điều không được tự suy |
|---|---|---|---|
| Đầu hóa đơn | Một billing document trong phạm vi nguồn | Khóa chứng từ theo nguồn, kèm SourceSystem khi hợp nhất | Một chứng từ luôn chỉ có một dòng hàng |
| Dòng hóa đơn | Một item của một billing document | Trong `I_BillingDocumentItem`, SAP nêu `BillingDocument` và `BillingDocumentItem` là các trường khóa | Số dòng hàng bằng số dòng kế toán |
| Dòng hạch toán | Một dòng theo góc nhìn kế toán đã chọn | Khóa của nguồn cụ thể; thường cần xem company, fiscal year, document, item và có thể ledger | Item ở posting view luôn đồng nhất với item ở ledger view |

Thông tin khóa của billing item được mô tả trong [Billing Document Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/2485c474abf344b8b25756b29ac18c1a.html). Tên CDS ở đây là điểm tra cứu ngữ nghĩa, **không** tự xác nhận view được phát hành cho cách khai thác, trích xuất hoặc edition đang triển khai. Tài liệu của chính view này lưu ý có thể xuất hiện billing document tạm trong quá trình tạo chứng từ. Vì vậy, khi chốt tập hóa đơn chính thức, phải xác minh loại chứng từ và chỉ báo tạm ở phần đầu, chẳng hạn điều kiện `BillingDocumentIsTemporary` rỗng được tài liệu nêu; không đếm mọi dòng view như hóa đơn đã hoàn tất.

Với hạch toán, không chép một bộ khóa “phổ quát” cho mọi nguồn. Ví dụ tài liệu [Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html) phân biệt `AccountingDocumentItem` với `LedgerGLLineItem`. [Journal Entry Item Browser](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/98a0b7ae68b14856acad8228201f77d7.html) còn thể hiện sổ, năm và các trường tiền tệ. Cần đọc metadata và kiểm tra tính duy nhất của chính nguồn chọn dùng.

### 2.2. Thêm cột không nhất thiết đổi grain, thêm chiều lặp thì có

Thêm tên khách hàng từ một bản ghi duy nhất đúng khóa và đúng hiệu lực có thể giữ nguyên số dòng. Nhưng nếu khách hàng có hai ngôn ngữ mô tả, hai địa chỉ hoặc nhiều khoảng hiệu lực cùng khớp, phép nối có thể làm một dòng fact thành nhiều dòng.

Tương tự, thêm `CurrencyRole` bằng cách chuyển ba cột tiền tệ sang ba dòng sẽ đổi grain thành “một dòng hạch toán × một vai trò tiền tệ”. Không thể tiếp tục đếm số dòng như số bút toán hay cộng mọi dòng tiền tệ với nhau. Nếu nhiều sổ cùng được lấy ra, cần giữ sổ trong grain và lọc sổ phù hợp; không cộng các cách biểu diễn song song như các giao dịch mới.

## 3. Khả năng cộng phụ thuộc đúng đối tượng đo

| Chỉ tiêu | Cấp đo tự nhiên trong bài | Quy tắc tổng hợp | Rủi ro khi mang xuống cấp nhỏ hơn |
|---|---|---|---|
| Số hóa đơn | Đầu hóa đơn | Đếm khóa chứng từ duy nhất trong phạm vi được phép | Đếm mỗi dòng hàng thành một hóa đơn |
| Giá trị thuần dòng hàng | Dòng hóa đơn | Cộng item đủ điều kiện trong cùng tiền tệ | Nhân tiền khi nối với nhiều dòng kế toán |
| Giá trị thuần đầu hóa đơn | Đầu hóa đơn | Mỗi hóa đơn tính đúng một lần | Lặp lại số tiền đầu cho từng item |
| Thuế đầu hóa đơn | Đầu hóa đơn | Mỗi chứng từ tính một lần theo định nghĩa nguồn | Tự gán toàn bộ thuế cho mỗi sản phẩm |
| Số lượng bán | Dòng hàng | Cộng sau khi chốt đơn vị và quy tắc dấu | Cộng EA với KG hoặc lặp số lượng qua kế toán |
| Doanh thu kế toán | Dòng tài khoản doanh thu phù hợp | Dấu và tập tài khoản được phê duyệt; cùng sổ, kỳ, tiền tệ | Cộng cả phải thu, thuế và doanh thu rồi gọi là doanh thu |
| Phát sinh phải thu của hóa đơn | Dòng tài khoản phải thu tương ứng | Phân biệt phát sinh với số dư/open amount tại thời điểm | Gọi tổng giá trị gốc là dư nợ hiện tại |
| Tỷ suất, đơn giá bình quân | Tỷ số của những đại lượng cùng phạm vi | Tính lại từ tử/mẫu đúng cấp | Cộng hay trung bình đơn giản các tỷ lệ con |

Một số tiền xuất hiện ở nhiều dòng không nhất thiết là dữ liệu trùng lỗi. Nó có thể là thuộc tính của cấp cha được lặp lại để hiển thị. Sai xảy ra khi mô hình cho phép cộng nó như measure của cấp con.

Không dùng `SUM(DISTINCT amount)` để chữa grain. Hai hóa đơn hợp lệ có cùng số tiền vẫn phải được tính cả hai. “Distinct theo giá trị tiền” loại bỏ các giao dịch khác nhau chỉ vì chúng bằng số.

## 4. Nhận diện quan hệ trước khi nối

Đầu hóa đơn với dòng hàng thường là quan hệ một–nhiều trong tập đã chọn. Nhưng giữa dòng hóa đơn và dòng hạch toán không được mặc định một–một. Hạch toán có thể có dòng khách hàng, thuế, doanh thu và các dòng phân bổ khác. Một số quy trình có chia/tổng hợp hoặc điều chỉnh; muốn gán quan hệ cụ thể phải có bằng chứng từ nguồn và cấu hình tương ứng.

```mermaid
flowchart LR
    H["Đầu hóa đơn: 1 dòng mỗi chứng từ"] --> I["Dòng hàng: nhiều item"]
    H --> R["Tham chiếu kế toán đã xác minh"]
    R --> J["Dòng hạch toán theo góc nhìn đã chọn"]
    I --> B["Tổng thuần theo chứng từ và tiền tệ"]
    J --> F["Tách doanh thu, thuế, phải thu"]
    F --> A["Tổng theo cùng chứng từ, sổ và tiền tệ"]
    B --> C["Đối soát cùng cấp chi tiết"]
    A --> C
    I --> P["Phân tích sản phẩm từ grain item"]
    C --> E["Lưu kết quả và ngoại lệ chưa khớp"]
```

Trước một phép nối, viết bốn điều:

- **Khóa nối:** những trường nào và có thiếu ngữ cảnh hệ thống/năm/công ty không?
- **Cardinality mong đợi:** mỗi dòng bên trái khớp tối đa bao nhiêu dòng bên phải?
- **Không khớp:** giữ lại để báo ngoại lệ hay loại? Vì sao?
- **Bảo toàn:** số dòng, số khóa và measure nào phải giữ nguyên sau nối?

Khai báo association/cardinality trong công cụ không làm dữ liệu tự tuân thủ. Cần kiểm tra số dòng thực tế. Trường tham chiếu chỉ có số hóa đơn mà thiếu loại/ngữ cảnh nguồn không phải bằng chứng đủ cho một liên kết duy nhất.

### 4.1. Bốn cách hợp lệ cho bốn mục đích khác nhau

1. **Bổ sung thuộc tính cấp cha vào item:** chỉ lấy cột mô tả cần dùng; giữ measure item, không cộng lại measure header.
2. **Đối soát hai tập fact:** tổng hợp riêng từng bên về grain chung rồi nối; giữ cả chứng từ chưa khớp.
3. **Điều hướng chi tiết:** liên kết đến danh sách dòng liên quan mà không tạo một bảng phẳng có measure cộng tùy ý.
4. **Phân bổ:** chỉ dùng khi nghiệp vụ cần, có cơ sở và quy tắc được duyệt. Lưu số gốc, trọng số, kết quả và chênh lệch làm tròn; không trình bày số phân bổ như số nguồn nguyên bản.

Nếu không có liên kết đáng tin giữa từng billing item và từng dòng doanh thu, vẫn có thể đối soát ở cấp chứng từ. Không suy rằng dòng kế toán có cùng vị trí 10/20 phải thuộc item 10/20, cũng không chia đều phải thu cho số dòng hàng rồi gọi đó là chi tiết kế toán.

## 5. Sản phẩm mẫu: hai hóa đơn cùng giá trị và phép nối làm tăng doanh thu

### 5.1. Đề bài và dữ liệu đầu vào

Bộ phận bán hàng muốn xem giá trị thuần theo sản phẩm. Kế toán muốn xác nhận tổng thuần khớp doanh thu đã ghi sổ. Dữ liệu giả lập cùng hệ thống S1, công ty VN10, năm tài chính 2026, kỳ tháng 11, cùng VND và sổ 0L; cả hai hóa đơn đã ghi sổ tại cutoff được chọn. Không có hủy, giảm giá, chênh lệch tỷ giá hay thanh toán trong phạm vi case chính.

**Đầu hóa đơn:**

| BillingDocument | Ngày lập | Giá trị thuần | Thuế | Tổng phải thu phát sinh |
|---|---|---:|---:|---:|
| B100 | 10/11/2026 | 150 | 15 | 165 |
| B101 | 11/11/2026 | 150 | 15 | 165 |
| **Tổng** | **2 chứng từ** | **300** | **30** | **330** |

**Dòng hàng:**

| BillingDocument | BillingDocumentItem | Sản phẩm | Số lượng EA | Giá trị thuần |
|---|---|---|---:|---:|
| B100 | 10 | P1 | 10 | 100 |
| B100 | 20 | P2 | 5 | 50 |
| B101 | 10 | P1 | 6 | 60 |
| B101 | 20 | P2 | 9 | 90 |

Mỗi dòng có khóa `(S1, BillingDocument, BillingDocumentItem)`. Số item 10 được dùng lại ở B100 và B101 là bình thường, không phải hai dòng trùng nhau.

**Dòng hạch toán đã được đối chiếu với tham chiếu nguồn:**

| JournalEntry | Line | BillingDocument liên quan | Nhóm tài khoản | Số tiền có dấu |
|---|---|---|---|---:|
| J900 | 1 | B100 | Phải thu | +165 |
| J900 | 2 | B100 | Doanh thu | -100 |
| J900 | 3 | B100 | Doanh thu | -50 |
| J900 | 4 | B100 | Thuế phải nộp | -15 |
| J901 | 1 | B101 | Phải thu | +165 |
| J901 | 2 | B101 | Doanh thu | -60 |
| J901 | 3 | B101 | Doanh thu | -90 |
| J901 | 4 | B101 | Thuế phải nộp | -15 |

Quy ước của tập giả lập là nợ dương, có âm. Doanh thu hiển thị dương bằng âm của tổng các dòng nhóm doanh thu. Không áp dụng quy ước này thêm lần nữa nếu nguồn đã cung cấp measure doanh thu chuẩn hóa dương.

J900 và J901 là nhãn rút gọn trong bài. Khóa lưu trữ vẫn phải đủ company, fiscal year, document, item và sổ/ngữ cảnh thích hợp theo nguồn. Cột liên kết BillingDocument ở đây được xác nhận từ bộ bằng chứng của case; không phải mọi API kế toán đều có sẵn hoặc điền được cột này cho mọi dòng.

### 5.2. Tính đúng ba góc nhìn

```text
Số hóa đơn = 2
Số item = 4
Số journal line trong sổ 0L = 8

Giá trị thuần theo item = 100 + 50 + 60 + 90 = 300
Doanh thu kế toán = -(-100 - 50 - 60 - 90) = 300
Thuế phải nộp = -(-15 - 15) = 30
Phải thu phát sinh = 165 + 165 = 330
Tổng số tiền có dấu của cả 8 dòng = 0
```

Tổng các dòng kế toán bằng 0 là kiểm tra cân bằng trong phạm vi này, **không phải** doanh thu bằng 0. Nó cũng chưa chứng minh đã trích đủ dữ liệu: bỏ toàn bộ J901 vẫn có thể để lại một tập cân bằng. Phải kiểm tra đủ chứng từ, khóa, thành phần và số tiền theo từng nhóm.

Bảng báo cáo sản phẩm mong đợi:

| Sản phẩm | Số lượng EA | Giá trị thuần |
|---|---:|---:|
| P1 | 16 | 160 |
| P2 | 14 | 140 |
| **Tổng** | **30** | **300** |

Không đưa `HeaderGrossAmount=165` xuống từng dòng rồi cộng theo sản phẩm. Nếu muốn báo phải thu hay thuế theo sản phẩm, phải yêu cầu nguồn item tương ứng hoặc thiết kế quy tắc phân bổ riêng. Đầu ra đó khác với báo cáo giá trị thuần ở trên.

### 5.3. Phép nối sai và bằng chứng tăng dòng

Người xây mô hình nối item với journal line bằng BillingDocument. Mỗi hóa đơn có hai item và bốn dòng hạch toán, nên kết quả cho mỗi hóa đơn là `2 × 4 = 8` dòng; cả hai hóa đơn thành 16 dòng.

| Kiểm tra | Trước nối | Sau nối sai | Kết luận |
|---|---:|---:|---|
| Khóa billing item duy nhất | 4 | 4 | Khóa duy nhất không tăng nhưng mỗi khóa lặp 4 lần |
| Số dòng kết quả | 4 item | 16 | Không còn grain một billing item |
| Tổng giá trị thuần item | 300 | 1.200 | Item amount bị lặp theo bốn dòng kế toán |
| Doanh thu lấy từ dòng kế toán | 300 | 600 | Mỗi revenue line bị lặp theo hai item |
| Số hóa đơn nếu dùng COUNT(*) | 2 | 16 | Đếm tổ hợp sau join thay vì chứng từ |

Dù `COUNT(DISTINCT BillingDocument)` trả lại 2, nó không sửa các measure khác. Và `SUM(DISTINCT HeaderNetAmount)` chỉ trả 150 thay vì 300 vì hai hóa đơn có cùng giá trị thuần.

### 5.4. Thiết kế đầu ra đúng

**Phiếu chốt grain và measure của case:**

| Mã tập | Grain | Measure được công bố | Cấm cộng/giả định |
|---|---|---|---|
| BILL_HEADER | SourceSystem + BillingDocument | Giá trị thuần đầu, thuế đầu, tổng gốc và số chứng từ | Không cộng số tiền đầu trên bản sao item |
| BILL_ITEM | SourceSystem + BillingDocument + BillingDocumentItem | Giá trị thuần item, số lượng theo đơn vị | Không coi một item là một journal line |
| JOURNAL_LINE | Khóa journal line theo metadata đã chọn, giữ sổ 0L | Số tiền có dấu, nhóm tài khoản và tiền tệ | Không trộn nhiều sổ, nhiều loại tiền hay actual/plan |
| RECON_BILL | Chứng từ trong phạm vi S1/VN10/2026/0L/VND đã chốt | Net_SD, Revenue_FI, Difference, tình trạng khớp | Không che chứng từ chưa hạch toán bằng inner join |

Ba quyết định thiết kế có lý do cụ thể:

1. **Giữ fact item riêng với fact journal.** Báo cáo sản phẩm dùng BILL_ITEM nên không chịu fanout từ dòng thuế/phải thu. Phân tích kế toán dùng JOURNAL_LINE nên không gán tùy ý sản phẩm cho một khoản phải thu tổng.
2. **Đối soát ở grain chung được chứng minh.** Tổng hợp riêng từng phía theo chứng từ và phạm vi đã chọn; dùng ánh xạ tham chiếu được kiểm tra. Nếu quan hệ thực tế là nhiều–nhiều, chuyển về một nhóm đối soát có danh sách thành viên, không nhân dòng rồi cộng lại.
3. **Giữ ngoại lệ như một đầu ra.** Thiếu ánh xạ, chưa ghi sổ hoặc sai loại tiền có trạng thái riêng. Một bảng chỉ chứa các dòng khớp không chứng minh phần bị rơi khỏi phép nối là không đáng kể.

Bảng đối soát cuối cùng:

| BillingDocument | Số item | Số journal line | Net_SD | Revenue_FI | Chênh lệch | Kết quả |
|---|---:|---:|---:|---:|---:|---|
| B100 | 2 | 4 | 150 | 150 | 0 | Khớp trong scope |
| B101 | 2 | 4 | 150 | 150 | 0 | Khớp trong scope |
| **Tổng** | **4** | **8** | **300** | **300** | **0** | **Đủ hai chứng từ** |

Các số lượng journal line lấy từ tập đã kiểm chứng độc lập, không đếm trên bảng item × journal. “Khớp” ở đây chỉ là kết quả mong đợi của bộ dữ liệu giả lập, chưa xác nhận một tenant thật đã đạt.

### 5.5. Ngoại lệ: hóa đơn đã lập nhưng chưa có hạch toán

Giả sử thêm B102 với một item P1 trị giá thuần 40, thuế 4, tổng 44 tại cutoff, nhưng chuyển kế toán chưa thành công. Đây là giả định mở rộng riêng, không sửa số của bộ dữ liệu chính.

- Tổng billing của cả ba chứng từ là 340, còn doanh thu đã ghi sổ của hai chứng từ vẫn 300.
- B102 phải xuất hiện với trạng thái “chưa hạch toán tại cutoff”; `Revenue_FI` là chưa có bằng chứng hạch toán, không được coi như một dòng doanh thu 0 đã xác nhận.
- Tập so sánh “chỉ hóa đơn đã hạch toán” vẫn có thể là 300 đối 300, nhưng phải ghi rõ đã loại B102 và trình bày danh sách chờ 40 riêng.
- Inner join loại B102 mà không báo là thất bại: màn hình khớp tổng chỉ vì bỏ trường hợp cần xử lý.
- Khi B102 được hạch toán ở kỳ khác, xét lại định nghĩa theo ngày lập và ngày hạch toán. Không tự chuyển kỳ trên báo cáo để ép mọi chênh lệch về 0.

## 6. Kiểm chứng kỹ thuật mà không đánh mất nghĩa nghiệp vụ

Các đoạn SQL sau là minh họa trên bảng staging giả định, **không phải** câu lệnh có thể chạy trực tiếp với CDS/API SAP. Tên và kiểu dữ liệu phải ánh xạ theo nguồn thật, khả năng SQL của công cụ và phạm vi được phép.

### 6.1. Phát hiện trùng khóa item

```sql
SELECT SourceSystem, BillingDocument, BillingDocumentItem,
       COUNT(*) AS RowsPerItem
FROM BillItem_Current
GROUP BY SourceSystem, BillingDocument, BillingDocumentItem
HAVING COUNT(*) <> 1;
```

Kết quả mong đợi là không có dòng. Tên `Current` có ý nghĩa: bảng này đã giải quyết phiên bản hiện hành theo contract. Nếu raw landing giữ nhiều lần trích cùng một item, không được xóa chúng tùy tiện chỉ để câu kiểm tra trên hết báo lỗi; phải phân biệt grain bản ghi nguồn với grain lượt nạp hoặc sự kiện.

### 6.2. Tổng hợp riêng trước khi đối soát

```sql
WITH ItemTotals AS (
    SELECT SourceSystem, BillingDocument, Currency,
           COUNT(*) AS ItemCount,
           SUM(NetAmount) AS NetSD
    FROM BillItem_InScope
    GROUP BY SourceSystem, BillingDocument, Currency
),
RevenueTotals AS (
    SELECT SourceSystem, BillingDocument, Currency,
           SUM(RevenueAmount) AS RevenueFI
    FROM JournalRevenue_ReconciledToBilling
    GROUP BY SourceSystem, BillingDocument, Currency
)
SELECT COALESCE(i.SourceSystem, f.SourceSystem) AS SourceSystem,
       COALESCE(i.BillingDocument, f.BillingDocument) AS BillingDocument,
       COALESCE(i.Currency, f.Currency) AS Currency,
       i.ItemCount, i.NetSD, f.RevenueFI,
       CASE WHEN i.BillingDocument IS NULL THEN 'FI_ONLY'
            WHEN f.BillingDocument IS NULL THEN 'NO_FI_MATCH'
            WHEN i.NetSD = f.RevenueFI THEN 'MATCH'
            ELSE 'AMOUNT_DIFFERENCE' END AS CheckStatus
FROM ItemTotals i
FULL OUTER JOIN RevenueTotals f
  ON i.SourceSystem = f.SourceSystem
 AND i.BillingDocument = f.BillingDocument
 AND i.Currency = f.Currency;
```

Hai bảng đầu vào đã được lọc phạm vi giống nhau; nguồn `JournalRevenue_ReconciledToBilling` là kết quả của bước ánh xạ được kiểm chứng, **không** phải quan hệ tự có. Nó chỉ chứa revenue line hợp lệ, số tiền chuẩn hóa dấu đúng một lần, cùng sổ 0L và VND. Không dùng SQL này để bỏ qua bước xác nhận tham chiếu từ kế toán sang billing.

Phép so bằng tuyệt đối phù hợp dữ liệu số nguyên triệu của bài. Với tiền có phần lẻ, contract phải chốt scale, phép làm tròn và ngưỡng chênh lệch được chấp nhận; không áp một epsilon tùy tiện để biến lỗi thành PASS.

### 6.3. Bộ kiểm tra trước và sau nối

Lưu ít nhất bốn bằng chứng cho mỗi bước:

- Số dòng, số khóa grain duy nhất và các khóa bị lặp.
- Tổng tiền theo Currency, loại tiền, công ty, kỳ và sổ đã chốt; không chỉ grand total.
- Số lượng và số tiền ở hai phía không khớp hoặc bị loại.
- Một vài chứng từ có nhiều item, nhiều dòng hạch toán và cùng giá trị tiền để thử phản ví dụ.

Nạp lại đúng cùng phạm vi vào tập current theo thiết kế đã chốt phải không làm tăng số item hoặc tiền chỉ vì nhận lại dữ liệu. Nhưng cơ chế delta, upsert hay replay thuộc contract của nguồn và công cụ; bài này chỉ xác định bằng chứng grain cần giữ, không khẳng định mọi connector SAP có cùng hành vi.

## 7. Khi triển khai trong Datasphere, BW/4HANA và SAC

Ở lớp trích xuất CDS, lưu khóa, dấu, tiền tệ, trạng thái và tham chiếu đủ cho grain cần bàn giao. Một nguồn chỉ trả số tổng không thể tự khôi phục các item đã bị tổng hợp mất.

Trong SAP Datasphere hoặc BW/4HANA, tách fact ở những grain khác nhau hoặc thiết kế liên kết được kiểm chứng. Nếu tạo mô hình tổng hợp, ghi rõ cấp dữ liệu đầu ra và quy tắc cộng của từng measure. Không dùng một bảng phẳng nhiều–nhiều như cách mặc định để “tiện kéo thả”. Tên công nghệ không thay thế được kiểm tra cardinality và đối soát.

Trong SAP Analytics Cloud, trường hiển thị và mức drill của biểu đồ phải phù hợp measure. Một ô tổng đúng ở cấp công ty không chứng minh giá trị phân theo sản phẩm đúng. Khi drill xuống, thử lại cả số tiền, số chứng từ và trường hợp không có ánh xạ.

Phân quyền cũng có thể làm thay đổi mẫu số: nếu người dùng chỉ được thấy item thuộc một đơn vị nhưng vẫn được đưa số tiền đầu của toàn hóa đơn, kết quả vừa sai grain theo phạm vi nhìn thấy vừa có thể lộ thông tin ngoài quyền. Cần chốt chính sách cho tổng và chi tiết, kiểm thử với tài khoản đại diện, không tự mở quyền để ép hai báo cáo bằng nhau.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả / nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Cộng HeaderGrossAmount sau khi nối xuống item | Hóa đơn hai item bị tính hai lần | Đo số tiền đầu ở grain header; dùng item measure cho báo cáo item |
| Nối item và journal bằng số hóa đơn rồi SUM | Hai bên đều nhiều dòng, tạo fanout | Kiểm tra cardinality; tổng hợp riêng về grain đối soát hoặc giữ hai fact |
| Dùng SUM(DISTINCT amount) | Hai hóa đơn B100/B101 cùng 150 bị tính một | Loại lặp theo khóa đúng nếu thật sự là lặp; không loại theo số tiền |
| Chỉ dùng số item làm khóa | Item 10 của nhiều chứng từ bị hợp nhất | Ghép đúng khóa chứng từ + item và ngữ cảnh nguồn |
| Cộng tất cả số tiền có dấu rồi gọi doanh thu | Case cân bằng về 0 dù doanh thu 300 | Chọn đúng nhóm tài khoản/measure, chốt dấu và phạm vi |
| Cộng số lượng qua nhiều đơn vị hoặc nhiều sổ | EA/KG bị trộn; cùng giao dịch có thể xuất hiện ở nhiều sổ | Tách đơn vị, chốt chuyển đổi và lọc sổ phù hợp trước tổng hợp |
| Inner join làm biến mất hóa đơn chưa ghi sổ | Tổng khớp giả tạo vì phần lỗi bị loại | Giữ ngoại lệ NO_FI_MATCH; báo cả tiền và số chứng từ bị loại khỏi scope |
| Gán dòng phải thu tổng cho từng sản phẩm | Tạo chi tiết không tồn tại ở nguồn và nhân tiền | Dùng nguồn phù hợp hoặc phân bổ được phê duyệt, gắn nhãn số phân bổ |

## 9. Bài thực hành

### Bài 1. Tính từ ba grain

Có hóa đơn C200 gồm item 10 giá trị thuần 80 triệu VND và item 20 giá trị thuần 20 triệu VND. Thuế giả định 10 triệu, tổng gốc 110 triệu. Kế toán có bốn dòng cùng sổ: phải thu +110, doanh thu -80, doanh thu -20, thuế -10. Không có chứng từ nào khác.

Yêu cầu: nêu grain của ba tập; tính số hóa đơn, số item, số journal line, giá trị thuần, doanh thu hiển thị dương và tổng số tiền có dấu. Giải thích vì sao hai số cuối không giống nhau.

### Bài 2. Dự đoán lỗi nối

Hai hóa đơn C201 và C202 đều có giá trị thuần đầu 120 triệu VND. C201 có ba item thuần 20/40/60 và năm dòng hạch toán; C202 có hai item thuần 50/70 và bốn dòng hạch toán. Mỗi item nối với mọi journal line cùng hóa đơn. Không cần tính các measure của journal vì đề không cung cấp số tiền các dòng đó.

Yêu cầu: tính số dòng kết quả, tổng NetAmount item bị báo sai và kết quả `SUM(DISTINCT HeaderNetAmount)` khi tính trên đầu hóa đơn. Nêu cách thiết kế để giữ giá trị thuần đúng 240.

### Bài 3. Chưa có tham chiếu item

Hóa đơn C203 có hai item P1/P2 thuần 60/40. Tập journal đã xác minh cho chứng từ có phải thu +110, một dòng doanh thu -100 và thuế -10; không có trường nào xác định revenue line thuộc P1 hay P2, không có quy tắc phân bổ được duyệt.

Yêu cầu: lập bảng những đầu ra có thể xác nhận từ dữ liệu và những đầu ra chưa thể xác nhận. Nêu grain đối soát an toàn và câu trả lời cho yêu cầu “doanh thu kế toán thực tế theo sản phẩm”.

### Bài 4. Tổng khớp sau khi bỏ hóa đơn lỗi

Tại cutoff, tập billing có C204 thuần 90 và C205 thuần 30 triệu VND. Chỉ C204 có hạch toán doanh thu đã xác minh +90 trong cùng kỳ/sổ/tiền tệ. C205 chưa ghi sổ. Một báo cáo inner join chỉ hiện C204 và báo “billing = kế toán = 90, chênh lệch 0”.

Yêu cầu: viết bảng đối soát hai chứng từ với trạng thái; tách tập tổng đã ghi sổ và tập chờ; đưa ra hai tiêu chí nghiệm thu không thể bị vượt qua chỉ bằng cách bỏ dòng C205.

## 10. Câu hỏi tự kiểm tra

1. Vì sao thêm tên sản phẩm từ một nguồn mô tả nhiều ngôn ngữ có thể làm sai tiền dù không thêm measure?
2. Khi hai hóa đơn có cùng số tiền, vì sao distinct theo số tiền khác distinct theo khóa?
3. Số dòng hạch toán có thể dùng làm số hóa đơn không? Điều kiện nào cần kiểm chứng trước khi đếm?
4. Tổng số tiền có dấu bằng 0 có chứng minh trích đủ doanh thu không? Cho một phản ví dụ từ case.
5. Khi hóa đơn 100 triệu đã được thanh toán một phần, vì sao số gốc của hóa đơn không đủ để báo dư nợ hiện tại?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1:** Header có một dòng mỗi chứng từ; item có một dòng mỗi chứng từ + item; journal có một dòng theo khóa dòng hạch toán của nguồn/sổ đã chọn. Có 1 hóa đơn, 2 item và 4 journal line. Thuần bằng 100; doanh thu bằng `-(-80 -20)=100`; tổng signed bằng `110 -80 -20 -10=0`. Tổng signed đo cân bằng giữa các loại tài khoản, không phải doanh thu.

**Bài 2:** C201 tạo `3 × 5=15` dòng; C202 tạo `2 × 4=8` dòng; tổng 23. Tổng thuần item sai là `120 × 5 +120 × 4=1.080`. Distinct số tiền đầu chỉ cho 120, không phải 240. Giữ BILL_ITEM riêng và cộng `20+40+60+50+70=240`; nếu cần đối soát kế toán thì tổng hợp từng fact về chứng từ theo phạm vi đã xác minh, không cộng trên bảng nối nhiều–nhiều.

**Bài 3:** Bảng đầu ra phải phân biệt điều có bằng chứng với điều chỉ là giả định:

| Đầu ra cần xác nhận | Giá trị theo dữ kiện | Mức xác nhận và nguồn bằng chứng |
|---|---:|---|
| Thuần bán hàng P1/P2 | 60 / 40 | Xác nhận từ hai billing item, không đổi tên thành revenue line |
| Thuần billing cấp chứng từ | 100 | Xác nhận bằng tổng item của C203 |
| Doanh thu kế toán cấp chứng từ | 100 | Xác nhận từ revenue line -100, chuẩn hóa dấu một lần |
| Phải thu phát sinh / thuế | 110 / 10 | Xác nhận từ các nhóm tài khoản trong đề |
| Doanh thu kế toán thực tế P1/P2 | Chưa xác định | Không có tham chiếu item hoặc phân bổ được phê duyệt |

Grain đối soát an toàn là C203 trong cùng phạm vi nguồn, công ty, kỳ, sổ và tiền tệ: billing 100 khớp doanh thu kế toán 100. Yêu cầu “doanh thu kế toán thực tế theo sản phẩm” chưa được đáp ứng vì một dòng -100 không chứng minh hai phần kế toán 60/40. Cần bổ sung nguồn hoặc ánh xạ; nếu nghiệp vụ chấp nhận phân bổ 60/40 thì phải phê duyệt và gắn nhãn phân bổ, không coi là hai dòng kế toán thực tế.

**Bài 4:** Bảng đối soát phải giữ cả hai chứng từ; đơn vị là triệu VND:

| Chứng từ | Billing thuần | Doanh thu FI đã xác minh | Chênh lệch đã so được | Trạng thái |
|---|---:|---:|---:|---|
| C204 | 90 | 90 | 0 | MATCH |
| C205 | 30 | Chưa có | Chưa so được | NO_FI_MATCH |

Tập đã ghi sổ có một chứng từ: billing 90 đối FI 90. Tập chờ có một chứng từ và billing 30; toàn scope có hai chứng từ, billing 120. Tổng FI đã có bằng chứng là 90, nên phần billing chưa được bao phủ là 30; đó là khoảng trống đối soát, không phải một dòng hạch toán bằng 0 của C205.

Hai tiêu chí nghiệm thu:

1. **Đủ khóa:** Cho đầu vào C204/C205, khi dựng kết quả thì cả hai khóa phải có trong bảng đối soát hoặc danh sách loại với lý do được duyệt. Chỉ còn C204 là FAIL dù số 90 khớp.
2. **Đủ giá trị và ngoại lệ:** Nhóm MATCH cộng nhóm chờ phải khôi phục hai chứng từ và billing 120; phần chờ 30 phải hiện cùng NO_FI_MATCH. Một báo cáo chỉ công bố tổng MATCH=FI=90 mà giấu nhóm chờ không đạt.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

**Câu 1:** Một item có thể khớp nhiều bản mô tả, khiến measure cũ bị lặp theo số bản khớp. Chọn ngôn ngữ/hiệu lực và xác nhận tối đa một bản ghi phù hợp trước nối; chỉ thêm cột không bảo đảm giữ nguyên grain.

**Câu 2:** Distinct theo số tiền chỉ giữ một giá trị 150 dù B100 và B101 là hai giao dịch. Distinct theo khóa giữ hai chứng từ; tiền phải được cộng tại grain đúng của chúng.

**Câu 3:** Không dùng trực tiếp. Một chứng từ có thể có nhiều journal line; một billing document cũng chưa chắc đã được ghi sổ hoặc có quan hệ đủ rõ với một journal entry. Cần chốt đối tượng đếm, tập loại chứng từ và ánh xạ nguồn; sau đó đếm khóa đúng thay vì COUNT(*) của kết quả nối.

**Câu 4:** Không. Bỏ toàn bộ J901 thì phần J900 vẫn cân bằng về 0 nhưng thiếu một hóa đơn doanh thu 150. Kiểm tra cân bằng phải đi cùng độ phủ chứng từ, khóa và tổng theo nhóm tài khoản.

**Câu 5:** Số gốc phản ánh phát sinh ban đầu; thanh toán, clearing, credit memo hoặc điều chỉnh có thể làm thay đổi số còn nợ. Muốn báo dư nợ phải chọn nguồn và quy tắc open amount tại thời điểm được xác định, không thay tên gross invoice amount thành outstanding balance.

</details>

## 12. Checklist nghiệm thu grain trước khi bàn giao

- [ ] Từ “hóa đơn” đã được gắn với đúng đối tượng và loại chứng từ của phạm vi.
- [ ] Mỗi fact có câu định nghĩa một dòng, khóa và ý nghĩa thời gian rõ ràng.
- [ ] Khóa nguồn được kiểm tra tính duy nhất; không bỏ context để hợp nhất nhiều hệ thống.
- [ ] Mỗi measure có grain đo, dấu, tiền tệ/đơn vị và quy tắc cộng được ghi lại.
- [ ] Cardinality mong đợi và hành vi của dòng không khớp đã được kiểm thử.
- [ ] Join không làm tăng số lần xuất hiện của một measure ngoài thiết kế được duyệt.
- [ ] Có ca hai chứng từ cùng số tiền để phát hiện cách sửa sai bằng SUM(DISTINCT amount).
- [ ] Có đối soát cùng grain và cùng sổ/kỳ/tiền tệ; không chỉ kiểm tra grand total.
- [ ] Hóa đơn chưa ghi sổ, thiếu ánh xạ hoặc khác kỳ vẫn có danh sách ngoại lệ.
- [ ] Chi tiết phân bổ được ghi nhãn riêng, không trình bày như dữ liệu gốc.
- [ ] Quyền tổng và chi tiết đã được chốt, không lộ số toàn hóa đơn qua tập item bị giới hạn.
- [ ] Hồ sơ bàn giao phân biệt số phát sinh, số dư và số chốt tại cutoff.

## 13. Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức. Chọn đúng edition/release và đối tượng trong hệ thống triển khai; đường dẫn tài liệu không xác nhận quyền khai thác, khả năng extraction hay ngữ nghĩa của một nguồn khác.

1. [SAP Help — Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7269b753128eb44ce10000000a174cb4.html): tra cấu trúc phần đầu/dòng của billing document và quan hệ với kế toán tài chính.
2. [SAP Help — Billing Document Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/2485c474abf344b8b25756b29ac18c1a.html): tra grain item, trường khóa và phạm vi đối tượng của `I_BillingDocumentItem`.
3. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html): tra điều kiện và trạng thái chuyển billing sang journal entry.
4. [SAP Help — Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html): tra tham số/định danh dòng posting view và các trường kế toán, tiền tệ, clearing.
5. [SAP Help — Journal Entry Item Browser](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/98a0b7ae68b14856acad8228201f77d7.html): đối chiếu các chiều ledger, company, fiscal year, document/item và các vai trò tiền tệ ở nguồn phân tích.
