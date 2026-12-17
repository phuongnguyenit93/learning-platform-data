# Theo dõi chứng từ đảo xuất hiện sau lần nạp đầu

> **Trọng tâm bài học:** theo dõi một chứng từ đảo từ SAP qua lần đọc thay đổi tới báo cáo, giữ nguyên dấu, khóa dòng và phạm vi quyền. **Nguyên tắc cốt lõi:** một tổng doanh thu không đổi có thể che đồng thời doanh thu bị ghi thừa ở công ty này và bị thiếu ở công ty khác; chỉ chốt số sau khi kiểm chứng đủ từng lượt và từng chứng từ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chứng từ đảo nghiệp vụ với bản ảnh thay đổi hoặc dấu xóa của cơ chế delta.
2. Theo dõi khóa của chứng từ gốc và chứng từ đảo qua initial, thu nhận thay đổi, biến đổi và công bố.
3. Tính số kiểm soát theo công ty, dấu và tập khóa để phát hiện sai lệch bù trừ.
4. Thiết kế nạp bù và chạy lại không làm mất bản gốc, nhân bản dòng đảo hoặc cộng lại doanh thu.
5. Nghiệm thu báo cáo và quyền người xem bằng cùng mốc dữ liệu, thay vì dựa vào tài khoản quản trị hay trạng thái job.

## 1. Vì sao chứng từ đảo dễ bị bỏ sót sau initial?

Lần nạp đầu có thể đúng tại thời điểm của nó nhưng không còn đủ để giải thích số cuối ngày. Một hóa đơn đã được đọc lúc 17:00 có thể có chứng từ đảo được ghi sổ sau đó. Nếu luồng chỉ lấy dữ liệu ban đầu hoặc lọc bỏ giá trị âm, báo cáo tiếp tục giữ doanh thu của hóa đơn đã có điều chỉnh. Nếu cùng lúc một công ty khác có doanh thu mới chưa được nạp, hai lỗi có thể bù nhau ở tổng chung.

Bài này thuộc phạm vi **Nạp đầu và delta** của phân tích dữ liệu SAP. Mục tiêu là thiết kế đường truy vết và bộ kiểm chứng dữ liệu, không phải hướng dẫn tạo, sửa hoặc đảo bút toán thật. Toàn bộ số, tên trường logic, mã hợp đồng và quan sát trong bài là dữ liệu học tập. Các thao tác khôi phục phải được ánh xạ sang thủ tục được hỗ trợ của nguồn, kết nối và công cụ đích đang dùng.

### 1.1. Ba câu hỏi phải trả lời riêng

| Câu hỏi | Bằng chứng cần có | Điều không đủ để kết luận |
|---|---|---|
| Nguồn đã có chứng từ đảo chưa? | Khóa nguồn, trạng thái đã ghi sổ, ngày hạch toán, tham chiếu và số tiền đúng nghĩa | Một nhãn “đã đảo” trên dòng gốc |
| Luồng đã nhận và áp dụng chứng từ đảo chưa? | Dòng thu nhận, mapping, kết quả ghi đích và điểm theo dõi thay đổi tương ứng | Tác vụ báo hoàn tất hoặc không còn lỗi kết nối |
| Báo cáo đã sử dụng phiên đầy đủ chưa? | Phiên công bố, tập khóa tiêu thụ, bộ lọc, quyền và số kiểm soát | Tổng trên dashboard bằng một con số kỳ vọng |

Không gom ba câu hỏi thành “delta chạy rồi”. Nguồn có thể đúng nhưng dữ liệu đã bị loại ở bước biến đổi. Đích vật lý có thể đúng nhưng mô hình tiêu thụ chỉ lấy số dương. Mô hình đúng có thể đang phục vụ bản chụp cũ cho người dùng.

### 1.2. Hợp đồng chỉ tiêu giới hạn cách xử lý bản đảo

Chỉ tiêu trong tình huống DT-06 là **tổng giá trị có dấu của các dòng doanh thu theo ngày hạch toán**, trong kỳ 06/2026, sổ 0L và phạm vi công ty được phép xem. Đây không phải số lượng hóa đơn còn hiệu lực, số dư khoản phải thu, tiền đã thu hoặc một chỉ tiêu doanh thu thuần bất kỳ khác.

Trong hợp đồng này, dòng gốc và dòng đảo đều đã ghi sổ và đều thuộc phạm vi. Vì số âm của bản đảo đã nằm trong amount, phép tổng hợp giữ cả hai dòng. Không được vừa nhận amount âm, vừa đổi dấu thêm lần nữa; cũng không được loại dòng gốc chỉ vì nó có liên kết tới bản đảo rồi vẫn cộng dòng đảo.

Một doanh nghiệp có thể định nghĩa một chỉ tiêu khác dựa trên trạng thái chứng từ. Đó là hợp đồng khác, cần tên measure và chính sách riêng. Không đổi nghĩa DT-06 giữa lúc sửa tải dữ liệu để làm cho tổng số khớp.

## 2. Phân biệt sự kiện nghiệp vụ với cách nguồn biểu diễn thay đổi

### 2.1. Chứng từ đảo không phải lệnh xóa dòng gốc

Trong nghiệp vụ kế toán, đảo chứng từ là một quá trình có quy tắc riêng. Tài liệu SAP phân biệt đảo thông thường và negative posting; các trường hợp và cấu hình được phép phụ thuộc ứng dụng, loại chứng từ, kỳ và hệ thống. Vì vậy, không suy từ tên “đảo” rằng mọi cột số tiền thô của mọi nguồn SAP đều mang dấu âm giống nhau.

Bài đã nhận một **SignedRevenue** được chuẩn hóa theo hợp đồng: dấu âm của dòng đảo đã có trong số tiền. Công việc phân tích là xác minh mapping từ measure nguồn được phép dùng đến SignedRevenue và giữ nó qua các lớp. Không tự thêm quy tắc `amount < 0` để nhận diện mọi bản đảo, cũng không tự suy dấu chỉ từ cờ chứng từ.

| Hiện tượng | Ý nghĩa trong mô hình bài học | Cách xử lý cần kiểm chứng |
|---|---|---|
| Dòng doanh thu mới | Có một khóa dòng mới và amount có dấu | Ghi đúng một dòng theo khóa |
| Chứng từ đảo đã ghi sổ | Một chứng từ nghiệp vụ riêng, có khóa và tham chiếu gốc | Giữ gốc và đảo nếu cả hai thuộc hợp đồng |
| Cờ/trạng thái của bản gốc thay đổi | Thuộc tính của một khóa đã tồn tại có thể được cập nhật | Áp dụng theo ngữ nghĩa nguồn, không cộng lại amount cũ |
| Bản ảnh sau thay đổi của cùng khóa | Trạng thái mới của bản ghi theo cơ chế đã khai báo | Không mặc định mỗi bản ảnh là một giao dịch mới |
| Delete kỹ thuật có khóa | Thông điệp loại bản ghi theo ngữ nghĩa của nguồn | Xử lý đúng hợp đồng delete; không đồng nhất với tiền âm |
| Reverse image trong một delta process | Một dạng bản ảnh kỹ thuật của cơ chế cập nhật | Giải thích theo record mode của tuyến, không chỉ theo tên giống “đảo” |

Trong một tuyến thực, việc ghi sổ bản đảo có thể làm xuất hiện bản ghi mới và đồng thời làm đổi thuộc tính trên bản gốc. Không cam kết rằng mọi nguồn chỉ phát ra một hàng, một operation hay một packet. Phải xác minh đối tượng nguồn, cơ chế delta và trạng thái đích cần đạt.

### 2.2. Hai tầng dấu phải được mô tả trong mapping

**Dấu nghiệp vụ** trả lời dòng đóng góp tăng hay giảm chỉ tiêu. **Ngữ nghĩa bản ảnh kỹ thuật** trả lời thông điệp cần được áp dụng như thế nào vào mô hình đích. Hai tầng có thể cùng xuất hiện nhưng không thay thế nhau.

Ví dụ, một after-image mang SignedRevenue = −120 của khóa chứng từ đảo có thể cần được ghi thành một dòng hiện trạng −120. Không được lấy chữ “after-image” làm lý do đổi số thành +120. Ngược lại, một before-image kỹ thuật không tự chứng minh có một chứng từ đảo nghiệp vụ mới cần hiển thị cho người dùng.

Đối với SAP BW/4HANA, cách xử lý after-image, additive image và các record mode phải phù hợp loại đối tượng đích và quy tắc cập nhật. Đối với CDS CDC, delete có thể chỉ có khóa và chỉ báo xóa theo cơ chế được mô tả. Không dùng một phép cộng chung cho tất cả thông điệp rồi hy vọng dòng âm sẽ tự sửa kết quả.

Một mapping cần ghi ít nhất:

- Cột nguồn nào là số tiền dùng cho chỉ tiêu; amount đó đã có dấu hay chưa.
- Currency/unit đi cùng; có scale hoặc phép quy đổi nào hay không.
- Khóa đối tượng nghiệp vụ và khóa dòng ở đích.
- Các metadata thay đổi mà tuyến thực sự cung cấp và ý nghĩa đã được xác minh.
- Khi cùng khóa xuất hiện nhiều lần, đâu là thứ tự hoặc version có thẩm quyền.
- Trường tham chiếu gốc–đảo được dùng để giải thích, không tự biến thành khóa thay thế.

DT-06 không có thuế, không đổi tỷ giá và không cần tính lại dấu từ debit/credit. Không đưa thêm các phép chuẩn hóa đó vào fixture.

### 2.3. Khóa của chứng từ đảo phải khác khóa chứng từ gốc

Khóa dòng của tình huống gồm:

```text
SourceSystem + CompanyCode + FiscalYear + AccountingDocument + LineItem
```

Toàn bộ dữ liệu thuộc sổ 0L. Sổ được giữ trong hợp đồng lựa chọn và trong dữ liệu truy vết; nếu phạm vi thiết kế thực mở ra nhiều ledger, phải kiểm lại hạt và khóa thay vì bỏ phân biệt ledger. Trong DT-06, không thêm ledger vào khóa rồi tuyên bố đó là một dữ kiện khác của đề.

Với công ty A, khóa chứa `61001/10` là dòng gốc; khóa chứa `61002/10` là dòng đảo. Tham chiếu INV-A giúp giải thích quan hệ, nhưng không được dùng `InvoiceReference = INV-A` làm khóa duy nhất của bảng phát sinh. Nếu upsert theo INV-A, hai dòng có thể ghi đè nhau và làm mất lịch sử.

Giữ mã ở dạng bảo toàn định dạng. Khi hệ thống thật dùng số chứng từ hoặc dòng có số 0 đầu, không ép sang số rồi ghép chuỗi để nối lại. Mọi phép nối phải dùng đủ các thành phần khóa có liên quan, không chỉ một số chứng từ nhìn có vẻ duy nhất.

## 3. Ví dụ hoàn chỉnh: tổng 120 đúng nhưng hai công ty đều sai

### 3.1. Hợp đồng DT-06

| Thuộc tính | Giá trị được chốt |
|---|---|
| Kỳ và sổ | Kỳ 06/2026, sổ 0L |
| Múi giờ nhật ký | Việt Nam, UTC+07:00 |
| Đơn vị | Triệu đồng, cùng loại tiền VND |
| Phạm vi nghiệp vụ | Các dòng doanh thu đã ghi sổ trong phạm vi ngày hạch toán |
| Measure | Tổng giá trị có dấu; dòng âm đã mang dấu trong amount |
| Hạt và khóa | Một dòng chứng từ; hệ thống S1, công ty, năm tài chính 2026, số chứng từ và dòng |
| Mốc đối chiếu cuối | 18:00 ngày 30/06/2026 |
| Chính sách bản đảo | Giữ cả gốc và đảo thuộc phạm vi; không loại riêng gốc sau khi đã cộng cả hai |
| Đích trước sửa | Chỉ có dòng công ty A, 61001/10, +120 |
| Giới hạn mô phỏng | Các cửa sổ L1–L3 mô tả nhật ký thử, không định nghĩa cơ chế delta SAP |

Không dùng “đến 18:00” để tự xây một bộ watermark theo đồng hồ nếu nguồn có subscription, queue, token hoặc quy tắc delta khác. Nhật ký thời gian giúp người học hiểu sự cố; quy trình thu nhận thực phải dựa trên cơ chế được nguồn hỗ trợ.

### 3.2. Bốn dòng nguồn cần có ở mốc 18:00

| Hệ thống | Công ty | Năm | Chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | SignedRevenue | Lượt dự kiến |
|---|---|---:|---|---|---|---:|---|
| S1 | A | 2026 | 61001/10 | 16:20 | INV-A | +120 | L1 |
| S1 | A | 2026 | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| S1 | B | 2026 | 62001/10 | 17:40 | INV-B | +75 | L3 |
| S1 | B | 2026 | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

Cả bốn dòng đều đã ghi sổ, cùng VND và không có thuế hoặc chuyển đổi tỷ giá. Đây là tập nguồn kiểm soát của fixture, không phải hướng dẫn tạo bốn bút toán trong SAP thật.

Tính độc lập từ nguồn:

```text
Công ty A = +120 − 120 = 0
Công ty B = +75 + 45 = 120
Tổng có dấu = 0 + 120 = 120
Tổng dương = 120 + 75 + 45 = 240
Tổng âm = −120
Số dòng = số khóa phân biệt = 4
```

Giá trị 0 của A được giải thích bằng **hai dòng bù trừ**. Nó khác một kết quả không có dòng. Nếu chỉ lưu subtotal 0, người dùng không thể biết bản đảo đã đến hay công ty A đơn giản bị mất khỏi dữ liệu.

### 3.3. Nhật ký sai ở L2 và L3

| Lượt | Phạm vi nhật ký thử | Nguồn kỳ vọng | Quan sát đã cho | Điều cần giữ trong hồ sơ |
|---|---|---|---|---|
| L1 | Chốt đến hết 17:00 | Một dòng +120 của A | Đích đã có 61001/10 | Định danh lượt, phạm vi, khóa và kết quả ghi |
| L2 | Sau 17:00 đến hết 17:30 | Một dòng −120 của A | Bị loại bởi quy tắc lọc dấu âm | Phiên quy tắc gây loại, số trước/sau filter, khóa bị loại |
| L3 | Sau 17:30 đến hết 18:00 | Hai dòng +75 và +45 của B | Bị bỏ qua khi tác vụ dừng | Bằng chứng chưa chạy/chưa hoàn tất, điểm dừng, phần phải khôi phục |

Với L2, có một dòng nguồn cần xử lý nhưng không có dòng hợp lệ được nạp sau filter sai. Với L3, không được ghi “đọc được 0 dòng” như một lần đọc thành công nếu tác vụ chưa thực hiện. `NOT_RUN`, `FAILED` hay một trạng thái sản phẩm tương ứng phải được phân biệt với “đã đọc hết, không có thay đổi”.

Tên trạng thái trong hồ sơ học tập là nhãn logic. Khi triển khai, lưu nguyên trạng thái và định danh request/object/run do công cụ thật cung cấp, kèm cách diễn giải; không đổi trạng thái kỹ thuật thành PASS chỉ vì tổng đang khớp.

### 3.4. Bảng đối chiếu trước sửa

Quy ước delta của bảng là **đích trừ nguồn** tại cùng mốc 18:00.

| Phạm vi | Dòng nguồn | Giá trị nguồn | Đích trước sửa | Đích − nguồn | Đích sau nạp bù |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 120 | +120 | 0 |
| B | 2 | 120 | 0 | −120 | 120 |
| Tổng | 4 | 120 | 120 | 0 | 120 |

Tổng delta bằng 0 vì `+120 + (−120) = 0`, không phải vì dữ liệu đầy đủ. Đích mới có một dòng, tổng dương 120 và tổng âm 0. Còn thiếu đúng ba khóa:

- S1/A/2026/61002/10: −120.
- S1/B/2026/62001/10: +75.
- S1/B/2026/62002/10: +45.

Không được kết luận “không có ảnh hưởng tài chính” rồi bỏ qua lỗi. Người quản lý A đang thấy doanh thu thừa 120; người quản lý B không thấy doanh thu 120; việc tổng hợp rộng hơn che mất cả hai sai lệch.

### 3.5. Nạp bù theo từng cổng, không phát hành giữa chừng

Bước đầu là sửa quy tắc loại số âm theo quy trình thay đổi đã được duyệt. Sau đó khôi phục L2 và L3 bằng cơ chế được nguồn hỗ trợ, giữ đủ bằng chứng nhận và áp dụng từng dòng. Không sửa số tiền nguồn hoặc chèn một dòng tổng hợp bù vào báo cáo.

| Trạng thái đối chiếu | Khóa ở đích | A | B | Tổng | Quyết định |
|---|---:|---:|---:|---:|---|
| Trước sửa | 1 | 120 | 0 | 120 | FAIL đầy đủ tại 18:00 |
| Đã khôi phục riêng L2 | 2 | 0 | 0 | 0 | Chưa phát hành: L3 còn thiếu |
| Đã khôi phục L2 và L3 | 4 | 0 | 120 | 120 | Đủ điều kiện kiểm các cổng tiếp theo |
| Chạy lại cùng phạm vi theo khóa | 4 | 0 | 120 | 120 | Chỉ PASS khi từng dòng giữ nguyên, không sinh bản sao |

Việc tổng tạm thời giảm từ 120 về 0 sau L2 là diễn biến đúng của **phần đã phục hồi**, nhưng chưa phải số cuối kỳ đầy đủ. Không dừng sửa ở đây để giữ lại con số 120 cũ cho “ổn định”. Cũng không phát hành số 0 mới như một bản chính thức trước khi L3 được kiểm chứng.

Nếu phục hồi thất bại sau khi mới áp dụng 62001/10, trạng thái ứng viên có ba khóa, A = 0, B = 75 và tổng = 75. Cần giữ rõ ứng viên chưa đầy đủ. Khi tiếp tục, phải về bốn khóa/tổng 120, không cộng lại 75 để thành 195. Đây là ca độc lập để thử xử lý gián đoạn, không cộng thêm vào nhật ký lỗi ban đầu.

### 3.6. Bốn quyết định thiết kế và lý do

1. **Giữ hạt dòng chứng từ thay vì chỉ subtotal theo công ty.** Nếu chỉ có A = 0, không phân biệt được đủ hai dòng bù trừ với thiếu cả hai. Khóa dòng và amount từng khóa là bằng chứng bắt buộc.
2. **Giữ gốc và đảo như hai dòng riêng của measure đã chốt.** Chúng giải thích lịch sử ghi sổ. Upsert theo INV-A hoặc xóa riêng gốc sẽ đổi nghĩa phép tính và mất truy vết.
3. **Tách trạng thái nhận dữ liệu, áp dụng và công bố.** Một dòng có trong raw chưa chứng minh nó đã qua filter hoặc đã được báo cáo dùng. Mốc hoàn tất chỉ được cập nhật sau khi kiểm chứng đủ phần thuộc trách nhiệm của lượt đó.
4. **Dùng công ty và quyền làm chiều kiểm soát, không chỉ tổng chung.** Lỗi của A và B bù nhau. Người dùng B có tổng 120 sau sửa không có nghĩa người đó được xem dòng A hay tổng ngoài phạm vi.

### 3.7. Phiếu nghiệm thu đầu-cuối DT-06

Sản phẩm bàn giao gồm hợp đồng tại mục 3.1, bốn dòng nguồn, log L1–L3, phiên quy tắc trước/sau sửa, bảng đối chiếu theo khóa/công ty/dấu, thử replay và bằng chứng quyền. Mọi quan sát mẫu dưới đây là mô phỏng, chưa phải kết quả SAP runtime.

| Cổng | Given — điều kiện | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| G1 — nguồn kiểm soát | Cùng mốc 18:00, kỳ 06/2026, sổ 0L | Đọc fixture đủ quyền đối soát | Bốn khóa, dương 240, âm −120, ròng 120; A0/B120 |
| G2 — chỉ ra lỗi | Đích chỉ có 61001/10 | So với G1 theo khóa và công ty | Thiếu ba khóa; A thừa 120/B thiếu 120 dù tổng delta 0 |
| G3 — sửa L2 | Quy tắc loại âm đã được sửa, giữ bằng chứng cũ | Khôi phục phần tương ứng L2 theo tuyến hỗ trợ | 61002/10 = −120 xuất hiện một lần; A hai khóa/0; L3 vẫn chưa hoàn tất |
| G4 — khôi phục L3 | G3 đã đạt | Nạp hai dòng B còn thiếu | B hai khóa/120; toàn bộ bốn khóa, 240/−120/120 |
| G5 — chạy lại | Đích đã có trạng thái đủ tại 18:00 | Phát lại cùng phạm vi bằng cơ chế đã kiểm chứng | Vẫn bốn khóa, từng amount và các tổng không đổi |
| G6 — quyền tiêu thụ | Cùng ứng viên đã đối chiếu | Thử U-A/U-B/U-AB/U-0 ở báo cáo, chi tiết và export | Đúng ma trận ở mục 6, không lộ dòng/tổng ngoài quyền |
| G7 — công bố | G1–G6 có bằng chứng đạt đúng phạm vi | Chấp thuận phiên mới | Lưu mốc dữ liệu, phiên, người xác nhận và lịch kiểm tiếp; không giả là đã chạy thật |

**Nhánh ngoại lệ:** nếu G3 có dòng raw −120 nhưng đích vẫn thiếu khóa 61002/10, khoanh vùng filter/mapping/ghi đích; G3 vẫn FAIL. Nếu G6 gặp lỗi dịch vụ không mở được, không tính đó là PASS từ chối quyền của U-0. Nếu G5 sinh bản sao, giữ ứng viên ngoài đường công bố cho tới khi xử lý cơ chế phát lại, không xóa tay vài dòng rồi ký rằng replay đã an toàn.

**Phiếu quan sát mẫu `DT-06-RECOVERY-V1`:** bảng sau điền kết quả mô phỏng để người nhận thấy cách nối lỗi với lần thử lại. P0→P3 là chuỗi trên cùng bốn chứng từ và mốc 18:00; P4/P4-R là nhánh quyền bắt đầu từ trạng thái đủ sau P3. Đây không phải log SAP, không xác nhận một thủ tục runtime đã được thực thi.

| Lượt trong phiếu | Điều kiện và thao tác | Quan sát mô phỏng | Quyết định và bằng chứng nối tiếp |
|---|---|---|---|
| P0 — nối G2 | Đối chiếu đích trước sửa với bốn khóa nguồn | Một khóa 61001/10; A120/B0, ròng120; thiếu ba khóa | FAIL đầy đủ dù delta tổng0; giữ log L2 bị loại/L3 chưa hoàn tất |
| P1 — G3 chưa sửa hết | Raw có 61002/10 = −120, nhưng filter ở nhánh ghi đích còn loại dòng âm | Đích vẫn một khóa/120 | G3 FAIL; bằng chứng raw không thay kết quả ghi. Sửa đúng nhánh filter qua phiên quy tắc được duyệt rồi thử lại |
| P1-R — retest G3 | Từ cùng đích một khóa, áp dụng lại phần L2 bằng cơ chế đã chọn | Hai khóa A, +120/−120; A0, B chưa có dòng, ròng0 | PASS phần L2 của fixture; HOLD công bố số đầy đủ vì L3 còn thiếu |
| P2 — ngắt giữa G4 | Từ P1-R, L3 mới áp dụng 62001/10 =75 rồi gián đoạn | Ba khóa, A0/B75/ròng75; chưa có 62002/10 | G4 chưa đạt; giữ bằng chứng phần đã áp dụng, không nâng mốc hoàn tất L3 |
| P2-R — retest G4 | Tiếp tục L3 có thể giao lại dòng75; xử lý lại đúng khóa và thêm dòng45 | Bốn dòng/bốn khóa, từng amount120/−120/75/45; A0/B120, dương240/âm−120/ròng120 | PASS dữ liệu fixture tới18:00; nếu thành195 hoặc năm dòng thì vẫn FAIL, không chữa bằng dòng bù |
| P3 — nối G5 | Nhận lại cùng phạm vi sau P2-R | Vẫn bốn dòng/bốn khóa, không khác amount/currency theo khóa | PASS replay đã mô phỏng; không suy ra exactly-once hoặc mọi kiểu mất kết nối đều đã được kiểm chứng |
| P4 — G6 lỗi export | U-B đọc export của trạng thái đủ nhưng nhận cả bốn khóa | Tổng120 vẫn đúng, song hai khóa A ngoài quyền bị lộ | G6 FAIL; giữ chi tiết bằng chứng trong phạm vi người xử lý được phép và rà soát đúng đường export |
| P4-R — retest G6 | Sửa thiết kế quyền được duyệt, thử lại các đường tiêu thụ của mục6.2 | U-A chỉ hai khóa A/0; U-B chỉ hai khóa B/120; U-AB đủ bốn/120; U-0 bị từ chối dữ liệu/tổng, không phải lỗi kết nối | PASS oracle quyền của fixture; cần thay bằng quan sát của danh tính thực trước khi ký runtime |

Phiếu chỉ kết luận **PASS phép tính và thiết kế bộ thử DT-06** sau các retest liên quan; không biến G7 thành chữ ký production. Hỗ trợ nguồn/tuyến thật, quy tắc triển khai, nhật ký áp dụng, thời gian truy vấn, quyền runtime và lần chạy lịch tiếp theo vẫn ghi **NOT_TESTED** khi chưa có bằng chứng thực. Giữ cả quan sát thất bại và kết quả sau sửa; chỉ xác nhận mốc hoàn tất theo trạng thái đã áp dụng/đối soát của từng lượt, không theo ngày giờ viết phiếu.

Người phụ trách nghiệp vụ xác nhận công thức và số đúng theo công ty. Nhóm phát triển bàn giao khóa dòng cùng quy ước bản đảo. Nhóm phân tích giữ đối soát và thử quyền. Nhóm vận hành ghi điểm dừng, lượt chạy bù, kiểm tra lịch kế tiếp và thời điểm công bố lại. Đây là phân công trong tình huống, không phải tên role chuẩn có sẵn trong SAP.

## 4. Theo dõi xuyên suốt đường dữ liệu SAP

### 4.1. Lập hợp đồng tuyến trước khi cam kết delta

Một thiết kế có thể lấy dữ liệu từ CDS được phép trích xuất, một DataSource ODP hoặc một đường tích hợp khác được hỗ trợ. Không lấy tên “SAP” hay “CDC” làm bằng chứng đủ. Hồ sơ cần chỉ rõ edition/release nguồn, object, kết nối, consumer, load mode, metadata thay đổi và giới hạn đã kiểm chứng.

Với SAP Datasphere replication flow, việc dùng Initial and Delta phụ thuộc tổ hợp nguồn/đích và khả năng của đối tượng. Cấu hình interval hoặc scheduled run cũng ảnh hưởng cách đọc trạng thái. Không yêu cầu một flow có delta luôn phải mang trạng thái Completed; cũng không lấy Active làm bằng chứng nó đã bắt kịp mốc 18:00.

Theo Run Settings được tài liệu SAP mô tả, `On Delta Interval` là kiểu chạy dài để kiểm thay đổi theo khoảng; `At Scheduled Time` xử lý phần delta có sẵn rồi hoàn tất. Luồng có lịch được tạm dừng qua lịch theo hướng dẫn của sản phẩm. Khi phục hồi, phải phân biệt resume với restart hoặc stop có/không dọn runtime state trong đúng cấu hình hỗ trợ; không chọn hành động chỉ vì nhãn tác vụ cũ là “dừng”. Các lựa chọn này không tự khôi phục dòng đã bị filter sai: vẫn cần xác minh khả năng đọc lại và đối chiếu L2/L3.

Với SAP BW/4HANA, kiểm delta process và cách cập nhật vào đối tượng đích trước khi giải thích các bản ảnh kỹ thuật. Việc source phát after-image không có nghĩa mọi tầng về sau được phép append rồi SUM. Nếu dùng một cơ chế additive, việc phát lại cùng sự kiện cũng phải được quản lý theo hợp đồng, không dựa riêng vào dấu âm để chống lặp.

Trong bài, trạng thái cuối cần bảo toàn bốn dòng phát sinh. Không viết tên CDS, extractor hoặc trường chuẩn giả rồi tuyên bố chúng có trên mọi tenant. Khi làm thật, thay tên logic bằng định danh đã được xác minh và lưu bằng chứng metadata của tuyến đó.

### 4.2. Sơ đồ bằng chứng của dòng đảo

```mermaid
flowchart TD
    A["Chứng từ gốc và đảo đã ghi sổ"] --> B["Nguồn được phép dùng và contract dấu"]
    B --> C["Initial hoặc delta theo cơ chế nguồn"]
    C --> D["Raw và định danh lượt nhận"]
    D --> E{"Đủ khóa và đúng metadata thay đổi?"}
    E -- "Không" --> X["Chặn ứng viên và giữ lỗi"]
    E -- "Có" --> F["Biến đổi bảo toàn amount có dấu"]
    F --> G["Áp dụng đúng khóa ở đích"]
    G --> H["Đối chiếu khóa, công ty và tổng dương âm"]
    H --> I{"Đủ L2 và L3 tại mốc 18:00?"}
    I -- "Chưa" --> X
    I -- "Đủ" --> J["Thử quyền, drill và export"]
    J --> K["Phê duyệt phiên công bố có bằng chứng"]
```

Sơ đồ không quy định mọi hệ thống phải lưu một raw table riêng. Nó phân tách trách nhiệm bằng chứng. Nếu nền tảng không cho xem payload ở một tầng, cần loại bằng chứng hỗ trợ khác, chẳng hạn log request, đối soát đích hoặc bộ thử quan sát được; không tự khẳng định một tầng đã đúng vì không nhìn thấy nó.

### 4.3. Những cột nên giữ trong bảng truy vết

| Nhóm | Ví dụ cột logic | Mục đích |
|---|---|---|
| Danh tính nguồn | SourceSystem, object, source release | Không lẫn dữ liệu nhiều hệ hoặc nhiều phiên nguồn |
| Khóa dòng | CompanyCode, FiscalYear, AccountingDocument, LineItem | Phát hiện thiếu, trùng hoặc ghi đè sai đối tượng |
| Phạm vi | Ledger, PostingDate, trạng thái nghiệp vụ | Tái hiện measure và các bộ lọc |
| Giá trị | SignedRevenue, Currency, scale | Giữ dấu và đơn vị; không cộng nhầm các số khác nghĩa |
| Liên hệ nghiệp vụ | Tham chiếu gốc/đảo nếu nguồn cung cấp | Giải thích, không thay thế khóa dòng |
| Theo dõi tải | Run/Request/Package hoặc token do tuyến cung cấp | Nối nhận–áp dụng–phục hồi; không tự chế checkpoint |
| Phiên quy tắc | MappingVersion, FilterVersion | Chứng minh lỗi loại âm đã được sửa ở đâu |
| Tiêu thụ | Candidate/Release ID, mốc dữ liệu | Phân biệt dữ liệu đã ghi với phiên đang phục vụ người dùng |

Không ghi mật khẩu, token truy cập hoặc dữ liệu rộng quyền vào một bản log chia sẻ. Định danh kỹ thuật phục vụ đối soát cũng phải được đặt trong phạm vi truy cập được duyệt.

### 4.4. Không dùng ngày hạch toán làm một watermark tùy tiện

Ngày hạch toán trả lời dòng thuộc kỳ báo cáo nào. Cơ chế nhận thay đổi trả lời dòng nào cần được thu nhận sau lần trước. Một chứng từ ghi sổ muộn có thể mang ngày hạch toán thuộc kỳ đã đọc. Do đó, quy tắc “lần sau chỉ lấy PostingDate lớn hơn ngày lớn nhất đã nạp” không tự bảo đảm nhận được chứng từ đảo hoặc điều chỉnh muộn.

DT-06 cho giờ ghi sổ để mô tả lịch thử. Không vì vậy suy rằng nguồn SAP có trường timestamp tương ứng, có cùng độ chính xác, đã commit theo thứ tự ấy hoặc hỗ trợ so sánh `>` với một mốc tự lưu. Nếu tuyến dùng delta queue hay subscription, dùng cơ chế đó và kiểm chứng các giới hạn retention/khôi phục theo nguồn thực.

Nếu nguồn chỉ cho phép full snapshot, cần một chiến lược ảnh chụp đầy đủ và thay thế phạm vi an toàn được duyệt. Không dùng snapshot chưa đủ trang hoặc đã bị filter âm như thể đó là một bản đầy đủ. Không suy “không nhận thấy khóa” đồng nghĩa “khóa đã bị xóa ở nguồn”.

### 4.5. Nhận dữ liệu, áp dụng dữ liệu và commit không đồng nghĩa

Một lượt L2 có thể đọc được dòng đảo rồi thất bại trước khi ghi đích. Một lượt khác có thể ghi đích nhưng chưa xác nhận trạng thái tiếp tục, khiến lần thử lại nhận cùng dữ liệu. Thiết kế cần làm rõ hành vi của công cụ ở từng trường hợp, không tự phát minh một giao thức xác nhận chung cho mọi SAP source.

Hồ sơ vận hành ít nhất phân biệt:

- Phạm vi được yêu cầu và phần nguồn xác nhận đã cung cấp.
- Phần đã qua kiểm tra dữ liệu và mapping.
- Phần đã được ghi bền vững/áp dụng thành công theo cơ chế đích.
- Phần đã đối soát đủ theo khóa và nhóm.
- Phiên đã được phép công bố cho người dùng.

Không tự cập nhật mốc hoàn tất chỉ vì đã gửi request đọc L3. Trong DT-06, bỏ L3 trong lúc dừng phải để lại một nghĩa vụ chưa hoàn tất, không biến mất khỏi nhật ký dưới nhãn “không có dữ liệu mới”.

## 5. Phục hồi mà không làm hỏng lịch sử gốc–đảo

### 5.1. Trình tự điều tra lỗi loại số âm

1. **Chốt lát điều tra.** Ghi kỳ, sổ, công ty, source object, mốc dữ liệu và danh tính được phép dùng để đối soát.
2. **Xác minh nguồn.** Với DT-06, kiểm đủ bốn khóa và amount đã chuẩn hóa. Không suy bằng một ảnh chụp tổng.
3. **Tìm điểm đầu tiên mất dòng.** Dòng 61002/10 có ở kết quả đọc, raw, sau filter, đích hiện trạng và mô hình tiêu thụ hay không?
4. **Đối chiếu quy tắc.** Nếu gặp `SignedRevenue > 0`, xác định đây là filter sai của measure hiện tại; sửa qua phiên thay đổi được duyệt.
5. **Xác định phần chưa được áp dụng.** Phân biệt L2 bị loại với L3 chưa chạy; kiểm cơ chế tiếp tục của nguồn còn khả dụng không.
6. **Khôi phục theo thủ tục hỗ trợ.** Nạp đúng phần thiếu hoặc phát lại một phạm vi đã được thiết kế an toàn; không đoán việc xóa/reset subscription là cần thiết.
7. **Đối soát trước công bố.** Kiểm bốn khóa, từng amount, A0/B120, 240/−120/120 và quyền; lưu kết quả thử lại.

Nếu không còn bằng chứng về đoạn thay đổi cần khôi phục hoặc nguồn không còn giữ phần đó, ghi rõ điều kiện bị thiếu. Chọn cách tái đồng bộ được hỗ trợ và được duyệt, có baseline và cổng đối soát riêng. Không nhảy mốc hoàn tất qua đoạn thiếu để luồng “chạy tiếp bình thường”.

### 5.2. Quy tắc áp dụng cho bảng hiện trạng dòng phát sinh

Mã giả sau mô tả **hợp đồng logic của fixture**, không phải API hay lệnh chạy trong SAP:

```text
for each normalized message from the supported source route:
    validate full business-line key and source operation semantics
    preserve SignedRevenue and Currency as defined by the measure

    if message is the authoritative state of a posted business line:
        apply that state to the same business-line key
        do not append a second active copy merely because this is a retry

    if message is a technical delete:
        apply only the documented delete semantics for that key and target
        do not interpret every negative amount as delete

    retain the route's supported trace of received and applied progress

reconcile candidate against the same authorized source boundary
publish only after required completeness and access checks pass
```

Phép “apply theo khóa” chỉ an toàn khi đã biết mô hình đích, thứ tự/version và semantics nguồn. Không giải quyết một cuộc đua bản ảnh cũ–mới bằng cách lấy `LoadTime` mới nhất nếu source order chưa được bảo toàn. Với một nguồn additive, hợp đồng sự kiện và cơ chế xử lý lại khác bảng hiện trạng; không áp nguyên mã giả upsert vào đó mà không đánh giá.

### 5.3. Tại sao nối bản đảo với gốc có thể nhân dòng?

Một bảng phát sinh có thể cần thêm số chứng từ gốc để giải thích. Nhưng bảng liên hệ nghiệp vụ không nhất thiết một–một ở mọi cấp hạt. Một chứng từ có nhiều dòng, một quan hệ chỉ ở header hoặc nhiều kiểu tham chiếu có thể khiến một dòng phát sinh khớp nhiều dòng tra cứu.

Trước và sau nối, kiểm:

- Số dòng vật lý và số khóa phát sinh phân biệt.
- Số bản khớp của từng khóa phát sinh.
- Tổng amount theo công ty và theo dấu.
- Các thuộc tính giải thích có nhất quán với hạt được công bố hay không.

Không dùng `SUM(DISTINCT SignedRevenue)` để chữa join nhân dòng. Hai giao dịch hợp lệ khác khóa có thể cùng số tiền; loại theo giá trị sẽ xóa đóng góp hợp lệ. Không chia tổng cho một hệ số đoán được. Sửa điều kiện nối hoặc mô hình quan hệ rồi kiểm lại tập khóa.

Trong DT-06, mục tiêu cuối vẫn là bốn dòng phát sinh. Nếu màn hình có một dòng tổng hợp “INV-A đã đảo, 0”, đó là một góc trình bày được xây trên hai dòng A, không phải lý do xóa hai dòng khỏi lớp bằng chứng.

### 5.4. Các biến thể lỗi phải được kiểm thử độc lập

Mỗi dòng trong bảng bắt đầu từ trạng thái chuẩn sau sửa hoặc điều kiện riêng được ghi, không cộng dồn các lỗi.

| Ca sai | Trạng thái lỗi cụ thể | Kết quả | Kiểm soát bắt được |
|---|---|---:|---|
| Đảo dấu lần hai | 61002/10 bị đổi từ −120 thành +120 | 4 khóa, tổng 360 | Amount theo khóa, tổng dương/âm |
| Xóa riêng gốc | Bỏ 61001/10 nhưng giữ đảo và hai dòng B | 3 khóa, tổng 0 | Tập khóa, A = −120 |
| Bỏ cả cặp A | Chỉ giữ hai dòng B | 2 khóa, tổng vẫn 120 | Tập khóa, count, 120/0 thay 240/−120 |
| Lặp riêng dòng đảo | Có hai bản vật lý của 61002/10 | 5 dòng, 4 khóa, tổng 0 | Count vật lý khác distinct, âm = −240 |
| Append L3 hai lần | Hai dòng B mỗi dòng xuất hiện hai lần | 6 dòng, 4 khóa, tổng 240 | B = 240, tổng dương = 360 |
| Append toàn bộ phạm vi lần hai | Bốn dòng chuẩn được append thêm nguyên bộ | 8 dòng, 4 khóa, tổng 240 | Count, distinct và replay |
| Dừng giữa L3 | Chỉ thêm 62001/10 sau khi L2 đã đúng | 3 khóa, tổng 75 | Thiếu 62002/10; chưa đủ L3 |
| Tiếp tục sai giữa L3 | Sau ca trên, cộng lại 75 rồi thêm 45 | 4 khóa phân biệt nhưng 5 dòng, tổng 195 | Số bản theo khóa và từng amount |

Đây là các oracle số học của fixture. Một runtime có thể chặn bản sao ngay tại khóa, trả lỗi hoặc áp dụng trạng thái theo cách được thiết kế; cần quan sát và ghi nhận thật. Không điền sẵn các tổng lỗi như thể chúng chắc chắn là output của mọi công cụ SAP.

## 6. Kiểm quyền và báo cáo ở cùng mốc dữ liệu

### 6.1. Ma trận đúng sau nạp bù

| Danh tính | Tập khóa được phép | Số dòng | Tổng đúng | Dấu hiệu cần giải thích |
|---|---|---:|---:|---|
| U-A | Hai dòng A: 61001/10 và 61002/10 | 2 | 0 | Có giao dịch bù trừ, không phải không có dữ liệu |
| U-B | Hai dòng B: 62001/10 và 62002/10 | 2 | 120 | Không có quyền đọc dòng A |
| U-AB | Cả bốn dòng | 4 | 120 | A0/B120, dương240/âm−120 |
| U-0 | Không được xem chi tiết hoặc tổng hợp | Không công bố dữ liệu | Không công bố tổng | Từ chối quyền đúng không đồng nghĩa lỗi mạng |

Trước sửa, U-B không có dòng dữ liệu ở đích. Sau sửa, U-A có hai dòng nhưng tổng bằng 0. Một giao diện biến mọi kết quả không có dòng hoặc bị từ chối thành số 0 sẽ xóa mất sự khác biệt này.

Nếu engine tổng hợp trên tập rỗng trả NULL, báo cáo cần trình bày theo hợp đồng chất lượng; không áp `COALESCE` một cách mù quáng cho cả trường hợp lỗi, thiếu dữ liệu hoặc không có quyền. U-0 không được nhận tổng 120 chỉ vì giao diện đã ẩn bảng chi tiết.

### 6.2. Thử trên đường tiêu thụ thực tế

Với mỗi danh tính, kiểm cùng mốc 18:00 qua các đường được thiết kế:

- Số tổng và phân rã công ty trên báo cáo.
- Truy ngược từ measure tới dòng chứng từ được phép.
- Bộ lọc, bỏ/chọn lại filter và variant nếu có.
- Xuất tệp trong phạm vi dữ liệu mà vai trò được phép xem.
- Đường dữ liệu/connection thực tế của mô hình, không chỉ preview bằng tài khoản xây dựng.

Tài khoản thu nhận có thể có phạm vi khác người xem. Không lấy output của tài khoản quản trị hoặc integration user để ký quyền U-A/U-B. Với bản sao dữ liệu tại Datasphere, phải thiết kế quyền ở lớp đích và các đường tiêu thụ phù hợp; không mặc định phạm vi quyền người dùng nguồn tự bảo vệ mọi bản sao.

SAP Datasphere cung cấp data access control để kiểm soát theo dòng ở các đối tượng phù hợp. Việc áp dụng, phân quyền space và đường truy cập raw/SQL cần được kiểm theo thiết kế thật. Bài không yêu cầu cấp thêm quyền hoặc chạy thử không được phê duyệt; chỉ xây oracle cho bộ thử phòng thủ trên dữ liệu giả lập.

### 6.3. Phiên dữ liệu phải đi cùng kết luận quyền

“U-B thấy 120” là một quan sát thiếu ngữ cảnh. Cần ghi ít nhất người thử, contract, phiên công bố, mốc dữ liệu, bộ lọc và tập khóa. Trong DT-06, U-B có hai dòng B/120 là đúng; U-B có cả bốn dòng/120 là lộ dữ liệu dù tổng không khác.

Tương tự, U-AB thấy 120 trước sửa và 120 sau sửa không có nghĩa hai phiên tương đương. Phiên đầu chỉ có một khóa A, phiên sau có bốn khóa A/B. Bằng chứng nghiệm thu phải lưu khác biệt đó, không chỉ thay ảnh chụp số tổng.

## 7. Bộ kiểm thử và hồ sơ công bố lại

### 7.1. Ca kiểm thử có oracle cụ thể

Các ca độc lập trừ khi bảng ghi rõ chuỗi. Kết quả kỳ vọng là của hợp đồng DT-06; phần hỗ trợ sản phẩm và hành vi runtime vẫn cần bằng chứng riêng.

| Mã | Điều kiện/thao tác | Kết quả bắt buộc | Loại lỗi được phát hiện |
|---|---|---|---|
| T01 | Đọc nguồn kiểm soát tại 18:00 | 4 khóa; A0/B120; 240/−120/120 | Sai oracle hoặc sai phạm vi |
| T02 | Đối chiếu đích ban đầu | Thiếu ba khóa; A +120/B −120; tổng delta 0 vẫn FAIL | Chỉ kiểm net toàn bộ |
| T03 | Theo dấu 61002/10 qua filter cũ | Chỉ ra quy tắc loại âm và bằng chứng bị loại | Đổ lỗi cho nguồn khi lỗi biến đổi |
| T04 | Sửa filter, khôi phục riêng L2 | 2 khóa A, tổng 0; chưa phát hành | Phát hành trước khi L3 đủ |
| T05 | Tiếp tục đúng L3 | B có 75/45; toàn bộ 4 khóa/120 | Bỏ lượt chưa chạy |
| T06 | Chạy lại cùng phạm vi sau đủ | Vẫn 4 dòng/4 khóa, amount không đổi | Append hoặc cộng lại |
| T07 | Thử đổi dấu bản đảo lần hai | Phát hiện 61002 sai +120, tổng 360 | Chuẩn hóa dấu hai lần |
| T08 | Thử bỏ cặp A | 2 khóa/120 phải FAIL | Tổng giữ nguyên che mất lịch sử |
| T09 | Thử xóa riêng gốc | A = −120 và toàn bộ 0 phải FAIL | Trộn chỉ tiêu trạng thái và phát sinh |
| T10 | Dừng sau dòng B đầu tiên | 3 khóa/75, không coi L3 hoàn tất | Mốc hoàn tất đi trước áp dụng |
| T11 | Tiếp tục/retry T10 theo thủ tục đã chọn | Về 4 khóa/120, không 195 | Lặp một phần lô |
| T12 | Bổ sung tham chiếu gốc–đảo | Vẫn 4 dòng phát sinh/120 | Join làm nhân hoặc mất dòng |
| T13 | U-A đọc, drill và export | Chỉ hai khóa A, tổng 0 | Giấu bản đảo hoặc nhầm zero/empty |
| T14 | U-B đọc, drill và export | Chỉ hai khóa B, tổng 120 | Dùng tổng khớp để bỏ kiểm quyền |
| T15 | U-AB đọc đủ | 4 khóa, A0/B120, 240/−120/120 | Thiếu phân rã công ty |
| T16 | U-0 yêu cầu dữ liệu | Không trả chi tiết hoặc tổng hợp | Ẩn giao diện thay quyền |
| T17 | Xem lại phiên trước sửa được giữ | Nhận diện là phiên 1 khóa/120 chưa đầy đủ tại 18:00 | Ghi đè lịch sử quan sát |
| T18 | Lịch chạy tiếp sau phục hồi | Có bằng chứng lượt được thực thi và nối tiếp đúng theo tuyến | Chạy bù một lần nhưng lịch vẫn dừng |

T18 không đặt thêm con số nghiệp vụ mới vì fixture chỉ có bốn dòng. Nếu thử lịch tiếp theo không có thay đổi, kỳ vọng trạng thái bốn khóa/120 được giữ và log xác nhận đã kiểm tra thành công; không tự sinh một chứng từ để làm bằng chứng.

### 7.2. Bộ số kiểm soát tối thiểu

Một đối soát đủ mạnh kết hợp nhiều kiểm tra, không xem chúng là các lựa chọn thay thế nhau:

1. Số dòng vật lý và số khóa phân biệt.
2. Khóa thiếu/thừa so với nguồn cùng mốc.
3. Amount, tiền tệ và trạng thái từng khóa.
4. Tổng có dấu theo công ty và theo toàn phạm vi được phép.
5. Tổng dương, tổng âm, số dòng dương/âm/0 nếu có.
6. Đúng lượt nhận, đúng mapping/filter version và trạng thái áp dụng.
7. Đúng phiên tiêu thụ và kết quả quyền ở các đường được dùng.

SQL dưới đây chỉ minh họa cách kiểm trên **hai tập fixture đã được chuẩn bị đúng quyền**. `EDU_EXPECTED_18` và `EDU_TARGET_CANDIDATE` là tên logic của dữ liệu học tập, không phải bảng SAP chuẩn. Không chạy vào hệ thống sản xuất hoặc tự tạo object từ ví dụ này.

```sql
-- Tổng kiểm soát: chạy riêng cho nguồn kỳ vọng và ứng viên đích.
SELECT
    CompanyCode,
    COUNT(*) AS PhysicalRows,
    SUM(CASE WHEN SignedRevenue > 0 THEN SignedRevenue ELSE 0 END) AS PositiveSum,
    SUM(CASE WHEN SignedRevenue < 0 THEN SignedRevenue ELSE 0 END) AS NegativeSum,
    SUM(SignedRevenue) AS NetSum
FROM EDU_TARGET_CANDIDATE
GROUP BY CompanyCode;

-- Khóa vật lý trùng: kết quả chuẩn phải rỗng.
SELECT
    SourceSystem, CompanyCode, FiscalYear, AccountingDocument, LineItem,
    COUNT(*) AS Copies
FROM EDU_TARGET_CANDIDATE
GROUP BY SourceSystem, CompanyCode, FiscalYear, AccountingDocument, LineItem
HAVING COUNT(*) <> 1;

-- Khóa nguồn còn thiếu: điều kiện nối giữ nguyên đầy đủ khóa của DT-06.
SELECT e.SourceSystem, e.CompanyCode, e.FiscalYear,
       e.AccountingDocument, e.LineItem, e.SignedRevenue
FROM EDU_EXPECTED_18 e
LEFT JOIN EDU_TARGET_CANDIDATE t
  ON t.SourceSystem = e.SourceSystem
 AND t.CompanyCode = e.CompanyCode
 AND t.FiscalYear = e.FiscalYear
 AND t.AccountingDocument = e.AccountingDocument
 AND t.LineItem = e.LineItem
WHERE t.AccountingDocument IS NULL;
```

Cần kiểm thêm khóa thừa theo chiều ngược lại và so field trên khóa đã khớp. Truy vấn tổng không thay thế hai bước đó. Nếu hai dòng sai amount bù nhau, tổng công ty vẫn có thể khớp; fixture chính không đưa ra lỗi này nhưng thiết kế so từng khóa vẫn phải bảo vệ trước nó.

### 7.3. Phiếu bằng chứng có thể bàn giao

```text
Contract: DT-06 / SignedRevenue / kỳ 06-2026 / ledger 0L
Source boundary: 30-06-2026 18:00 +07:00, bằng chứng nguồn cùng phạm vi
Business key: S1 + CompanyCode + FY2026 + document + line
Source expected: 4 keys; A=0; B=120; positive=240; negative=-120; net=120
Before fix: 1 key; A=120; B=0; net=120; missing=3
Root causes: L2 negative filter; L3 not completed after task stopped
Rule version: ghi phiên trước và sau sửa khi thử thật
Recovery route: định danh thủ tục được hỗ trợ và phê duyệt thực tế
After recovery: 4 physical rows / 4 keys, amounts 120/-120/75/45
Replay: cùng phạm vi giữ nguyên từng khóa và amount
Access: U-A 2/0; U-B 2/120; U-AB 4/120; U-0 không dữ liệu/tổng
Evidence status: fixture checked; SAP runtime chưa thử phải ghi NOT_TESTED
Publication: chỉ sau bằng chứng các cổng bắt buộc và người có thẩm quyền chấp nhận
```

Không điền hash, run ID hay thời gian truy vấn giả để làm phiếu trông hoàn chỉnh. Khi chạy thử thật, đo và ghi giá trị thật; nếu chưa đo thì ghi chưa đo. Lưu bằng chứng ở nơi người nhận được phép xem; không kèm toàn bộ dữ liệu rộng quyền chỉ để giải thích một lỗi của công ty A.

### 7.4. Công bố lại và theo dõi sau sửa

Giữ bản trước sửa hoặc nhật ký bất biến đủ tái hiện quan sát. Bản mới cần có mốc dữ liệu và định danh riêng, nêu phần đã khôi phục. Nếu chưa có thiết kế cho người dùng xem lại bản cũ, ít nhất bằng chứng kiểm toán của lần đối soát phải không bị ghi đè bởi bảng hiện trạng.

Trước công bố lại, xác nhận:

- L2 và L3 đều đã kiểm chứng, không chỉ “đã bấm chạy”.
- Mốc hoàn tất phản ánh phần đã áp dụng và đối soát, không lấy giờ hiện tại làm bằng chứng bắt kịp.
- Người dùng không nhìn thấy ứng viên giữa chừng như một bản chính thức đầy đủ.
- Lịch kế tiếp hoạt động và không giữ lại filter dương ở một nhánh khác.
- Người có trách nhiệm đã xác nhận số theo công ty và quyền, không chỉ ảnh tổng 120.

Nếu runtime không có chức năng công bố ứng viên/phiên nguyên tử, phải ghi giới hạn đó và thiết kế biện pháp vận hành được duyệt. Không mặc định rằng mọi hệ SAP có một nút “publish snapshot” như mã logic trong bài.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả hoặc dấu hiệu | Cách sửa và kiểm tra lại |
|---|---|---|
| Lọc `amount > 0` để lấy doanh thu | Mất −120, A vẫn 120 | Khôi phục quy tắc measure có dấu; kiểm khóa đảo và tổng âm |
| Chỉ nhìn tổng 120 trước/sau | Không thấy A thừa/B thiếu | So công ty, khóa, count và tổng theo dấu |
| Đổi dấu lại mọi chứng từ có cờ đảo | −120 thành +120, tổng 360 | Xác minh mapping nguồn; chuẩn hóa dấu đúng một lần |
| Coi mọi amount âm là delete | Mất dòng điều chỉnh hợp lệ | Tách operation kỹ thuật khỏi dấu nghiệp vụ |
| Loại gốc khi đã nhận cả gốc và đảo | A thành −120 | Giữ đúng chính sách phát sinh; chỉ đổi chính sách bằng contract riêng |
| Upsert theo tham chiếu INV-A | Gốc và đảo ghi đè nhau | Dùng khóa dòng đầy đủ; giữ tham chiếu để giải thích |
| Append mỗi lần retry | Nhân bản L3 hoặc toàn phạm vi | Dùng semantics đích/khôi phục đã kiểm chứng; thử replay và count theo khóa |
| Đánh dấu L3 đọc 0 dù chưa chạy | Mất nghĩa vụ khôi phục | Phân biệt chưa chạy, lỗi, hoàn tất rỗng; giữ log gốc |
| Nâng mốc hoàn tất trước khi ghi/đối soát | Lần sau bỏ qua phần thiếu | Theo đúng cơ chế commit/tiếp tục của tuyến, không tự nhảy mốc |
| Ghép theo PostingDate để tìm mọi delta | Có thể bỏ chứng từ hạch toán lùi ngày | Tách trục báo cáo khỏi cơ chế nhận thay đổi được hỗ trợ |
| Nối gốc–đảo làm tăng số dòng | Tổng hoặc chi tiết bị nhân | Kiểm cardinality theo khóa phát sinh, sửa join; không SUM DISTINCT amount |
| Phát hành sau L2 vì A đã đúng | Toàn bộ đang 0, B vẫn thiếu | Chặn số đầy đủ tới khi L3 và quyền được kiểm chứng |
| Dùng tài khoản quản trị ký quyền | Không phát hiện lộ dữ liệu người xem | Thử từng danh tính trên đường tiêu thụ thực |
| Ghi PASS quyền khi dịch vụ lỗi | Chưa chứng minh ca từ chối | Sửa lỗi kỹ thuật, chạy lại bộ thử quyền và giữ quan sát cũ |

## Bài thực hành

Các bài dùng DT-06, đơn vị triệu đồng, cùng VND và dấu âm đã nằm trong amount. Các biến thể ở bài 3–5 là độc lập, không cộng lỗi giữa các bài. Phần đáp án đặt riêng bên dưới.

### Bài 1 — Bác bỏ kết luận tổng đúng

Tại 18:00, nguồn có A: +120/−120 và B: +75/+45. Đích chỉ có A +120. Một báo cáo đối soát ghi “nguồn 120, đích 120, chênh 0, đạt”.

1. Lập chênh đích trừ nguồn theo A, B và tổng.
2. Liệt kê ba khóa thiếu bằng đủ công ty/năm/chứng từ/dòng, hệ thống S1.
3. Tính count, tổng dương và tổng âm của nguồn và đích.
4. Viết một kết luận ngắn nêu vì sao chưa được phát hành tại mốc 18:00.

### Bài 2 — Khôi phục đúng L2 và L3

L2 đã loại dòng −120 vì filter dương. L3 chưa hoàn tất do tác vụ dừng. Quy tắc đã được sửa theo phê duyệt, và tuyến thực có thủ tục khôi phục được xác minh cho phần tương ứng.

1. Nêu trạng thái sau khi chỉ khôi phục L2: khóa, A/B/tổng, phần còn thiếu.
2. Nêu trạng thái sau L3: count, distinct, tổng theo dấu và theo công ty.
3. Viết hai tiêu chí Given–When–Then: một cho hoàn tất L3, một cho chạy lại cùng phạm vi.
4. Mốc hoàn tất có được cập nhật ngay khi gửi yêu cầu đọc L3 không? Cần bằng chứng nào?

### Bài 3 — Hai sai lầm về bản đảo

Bắt đầu lại từ tập đúng bốn dòng. Ứng viên X đổi riêng −120 thành +120. Ứng viên Y bỏ riêng gốc +120 nhưng giữ −120/+75/+45. Ứng viên Z bỏ cả hai dòng A.

1. Tính count và tổng mỗi ứng viên.
2. Ứng viên nào vẫn có tổng 120? Vì sao vẫn sai?
3. Viết cách sửa ở tầng mapping/filter mà không sửa số nguồn.
4. Phân biệt chứng từ đảo nghiệp vụ với technical delete trong kết luận.

### Bài 4 — Dừng giữa L3 và replay

Sau khi L2 đã đúng, lượt L3 mới ghi được 62001/10 = +75 rồi dừng. 62002/10 = +45 chưa ghi. Một cách tiếp tục sai append lại +75 rồi append +45. Một cách khác đã kiểm chứng nhận lại cùng bản ghi nhưng áp dụng đúng khóa hiện trạng.

1. Tính trạng thái ngay khi dừng: số khóa, A/B/tổng.
2. Tính số dòng vật lý, khóa phân biệt và tổng của cách tiếp tục sai.
3. Nêu trạng thái cuối của cách áp dụng đúng khóa trong phạm vi fixture.
4. Viết một tiêu chí nghiệm thu bắt được lỗi dù thông báo tác vụ là thành công.

### Bài 5 — Quyền và hai kiểu số 0

Sau sửa, U-A nhận hai dòng A và tổng 0; U-B nhận hai dòng B và tổng 120; U-AB nhận bốn dòng và tổng 120. Một export cho U-B chứa cả bốn dòng nhưng chỉ hiển thị tổng 120. U-0 bị lỗi mạng khi mở báo cáo.

1. Đánh giá kết quả export U-B.
2. Có được ký ca từ chối quyền của U-0 là PASS không?
3. Giải thích U-B không có dòng trước sửa khác U-A có tổng 0 sau sửa thế nào.
4. Nêu những đường cần thử lại ngoài ô tổng và bằng chứng nên lưu.

### Bài 6 — Lập phiếu bàn giao có giới hạn

Chỉ có kết quả tính trên fixture và log mô phỏng L1–L3. Chưa có nguồn CDS thật, run thực, thời gian truy vấn đo được hoặc thử quyền trên kết nối thực tế.

Hãy viết một phiếu tối đa mười dòng gồm: công thức, mốc, số trước/sau, nguyên nhân, ba dòng cần khôi phục, replay, quyền, phần đã kiểm chứng, phần chưa kiểm chứng và điều kiện công bố. Không tạo run ID, hash hay thời gian giả. Nêu ai xác nhận nghiệp vụ, ai bàn giao mapping, ai giữ đối soát và ai theo dõi lịch kế tiếp.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý đối chiếu sáu bài thực hành</summary>

**Bài 1.** A: 120−0 = +120; B: 0−120 = −120; tổng 120−120 = 0. Thiếu S1/A/2026/61002/10, S1/B/2026/62001/10 và S1/B/2026/62002/10. Nguồn có 4 dòng/4 khóa, dương240, âm−120; đích 1 dòng/1 khóa, dương120, âm0. Kết luận: tổng delta 0 che hai sai lệch công ty và ba khóa thiếu; chưa đủ dữ liệu tới 18:00, phải sửa filter âm và khôi phục phần L2/L3 trước khi nghiệm thu công bố.

**Bài 2.** Chỉ L2: hai khóa A, A0/B0/tổng0, vẫn thiếu hai khóa B. Sau L3: 4 dòng/4 khóa, A0/B120, dương240/âm−120/ròng120. GWT thứ nhất: Given A có đủ gốc/đảo và L3 phải có hai khóa B, When khôi phục phần L3 theo thủ tục đã xác minh, Then chỉ thêm đúng 62001/10=75 và 62002/10=45, tổng cuối120 và không thiếu khóa. GWT replay: Given trạng thái đủ tại cùng biên, When nhận lại phạm vi đã thử, Then vẫn 4 dòng/4 khóa và từng amount không đổi. Không cập nhật mốc chỉ khi gửi request; cần bằng chứng phần được áp dụng/commit và đối soát theo hợp đồng của tuyến, kèm log phần hoàn tất.

**Bài 3.** X: 4 khóa, 120+120+75+45 = 360. Y: 3 khóa, −120+75+45 = 0. Z: 2 khóa, 75+45 = 120. Z vẫn sai vì bỏ lịch sử gốc–đảo và sai tập phát sinh, tổng dương120/âm0 không khớp chuẩn. Khôi phục dấu đã chuẩn hóa và giữ cả hai dòng A; kiểm filter/mapping, không thay số nguồn hoặc thêm dòng bù. Chứng từ đảo là dòng nghiệp vụ có khóa riêng trong contract, technical delete là ngữ nghĩa thông điệp của tuyến; không suy một cái từ dấu âm của cái kia.

**Bài 4.** Khi dừng có ba khóa: hai A và một B, A0/B75/tổng75. Tiếp tục sai tạo 5 dòng vật lý, 4 khóa phân biệt, tổng 0+75+75+45 = 195. Cách áp dụng đúng đã được kiểm chứng trả bốn dòng/bốn khóa và B120/tổng120. GWT: Given 62001 đã áp dụng trước gián đoạn, When tiếp tục với cùng dữ liệu theo thủ tục, Then mỗi khóa B xuất hiện một lần, count vật lý=distinct=4 và net120; task success nhưng195 hoặc count5 phải FAIL.

**Bài 5.** Export U-B lộ hai dòng A dù tổng120 đúng; ca quyền FAIL. Lỗi mạng của U-0 là BLOCKED/chưa chứng minh từ chối quyền, cần sửa kỹ thuật và thử lại. U-B trước sửa không có dòng vì B bị thiếu; U-A sau sửa có hai dòng bù trừ và số0 hợp lệ của contract. Thử báo cáo, drill, filter/variant, export và đường kết nối được dùng bằng từng danh tính; lưu tập khóa, mốc/phiên, expected/actual và bằng chứng đúng quyền, không lấy tài khoản quản trị làm thay thế.

**Bài 6.** Phiếu mẫu: “DT-06, tổng có dấu theo PostingDate, kỳ06/2026/0L, mốc18:00+07. Trước:1 khóa/120, A120/B0. Sau kỳ vọng:4 khóa/120, A0/B120, dương240/âm−120. L2 loại âm; L3 chưa hoàn tất. Khôi phục 61002/10−120 của A và 62001/10+75,62002/10+45 của B theo tuyến hỗ trợ. Replay giữ nguyên4 khóa và từng amount. Quyền U-A2/0, U-B2/120, U-AB4/120, U-0 không dữ liệu/tổng. Đã kiểm chứng số fixture; nguồn/run/query time/quyền runtime NOT_TESTED. Chỉ công bố sau bằng chứng tích hợp và xác nhận có thẩm quyền.” Nghiệp vụ ký công thức/số công ty; phát triển bàn giao khóa/quy ước bản đảo; phân tích giữ đối soát/thử quyền; vận hành giữ điểm dừng, chạy bù và kiểm lịch/công bố lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng nguồn bằng tổng đích tại 18:00 không chứng minh đã nhận chứng từ đảo?
2. Khi amount đã là −120, có cần đổi dấu thêm vì cờ bản đảo không?
3. Vì sao không nên dùng INV-A làm khóa của bảng phát sinh?
4. Dòng âm của bản đảo khác một thông điệp delete chỉ mang khóa ở điểm nào?
5. Sau khi chỉ khôi phục L2 và tổng về 0, có được công bố số cuối kỳ không?
6. Vì sao PostingDate của báo cáo không tự trở thành watermark delta an toàn?
7. Vì sao U-B có tổng120 không đủ chứng minh quyền đã đúng?
8. Trạng thái Active hoặc tác vụ thành công chứng minh được gì và chưa chứng minh được gì?

<details>
<summary>Mở đáp án ngắn cho tám câu tự kiểm tra</summary>

1. Đích thừa120 ở A và thiếu120 ở B; các sai lệch bù nhau. Cần khóa, công ty, count và tổng theo dấu.
2. Không trong DT-06. Dấu đã được chuẩn hóa; đổi lại làm bản đảo thành+120. Nguồn thật cần mapping được xác minh, không áp giả định này cho mọi amount thô.
3. Gốc và đảo cùng tham chiếu nhưng khác khóa chứng từ. Dùng tham chiếu làm khóa có thể ghi đè một dòng hoặc làm mất lịch sử.
4. Dòng đảo là phát sinh nghiệp vụ có số tiền và khóa riêng; delete là thao tác kỹ thuật phải hiểu theo nguồn/đích. Tiền âm không tự có nghĩa xóa.
5. Không. Hai dòng B của L3 còn thiếu; phải giữ nhãn ứng viên chưa đầy đủ tới khi đủ L3 và các cổng khác.
6. Ngày hạch toán xác định kỳ của measure, không bảo đảm thứ tự tạo/commit/thay đổi. Phải dùng cơ chế nhận thay đổi được tuyến hỗ trợ và thử tình huống đến muộn.
7. U-B chỉ được hai khóa B. Có cả bốn khóa vẫn cho tổng120 nhưng lộ A; phải thử tập khóa và mọi đường tiêu thụ liên quan.
8. Chúng là bằng chứng trạng thái kỹ thuật của run theo cấu hình. Chưa chứng minh đủ bốn khóa, đúng dấu/công ty, đã bắt kịp18:00 hoặc quyền đúng; cần đối soát và bằng chứng tiêu thụ riêng.

</details>

## Checklist nghiệm thu theo dõi bản đảo

- [ ] Định nghĩa SignedRevenue, ngày hạch toán, kỳ, ledger, tiền tệ và scale được chốt.
- [ ] Nguồn–release–giao diện–consumer–load mode có bằng chứng hỗ trợ đúng tuyến.
- [ ] Mapping phân biệt dấu nghiệp vụ với record mode/operation kỹ thuật.
- [ ] Khóa dòng giữ đủ hệ thống, công ty, năm, chứng từ và dòng; tham chiếu không thay khóa.
- [ ] Gốc và đảo được giữ theo đúng contract, không xóa riêng một phía hoặc đổi dấu hai lần.
- [ ] L2 bị loại và L3 chưa hoàn tất được ghi thành hai nguyên nhân khác nhau.
- [ ] Phạm vi đối soát tại18:00 có đủ4 khóa và từng amount120/−120/75/45.
- [ ] A0/B120 và dương240/âm−120/ròng120 đều khớp, không chỉ tổng chung.
- [ ] Sau sửa riêng L2 vẫn chặn số cuối đầy đủ vì L3 còn thiếu.
- [ ] Chạy lại/tiếp tục sau gián đoạn không tạo bản sao và không cộng lặp amount.
- [ ] Join gốc–đảo không nhân/mất dòng phát sinh, không chữa bằng SUM DISTINCT amount.
- [ ] Mốc hoàn tất chỉ tiến theo phần đã được áp dụng và kiểm chứng đúng cơ chế.
- [ ] U-A/U-B/U-AB/U-0 được thử trên báo cáo, chi tiết, filter và export bằng danh tính tương ứng.
- [ ] Bằng chứng phân biệt fixture PASS với nguồn, run, hiệu năng và quyền runtime chưa thử.
- [ ] Lưu quan sát trước/sau, phiên quy tắc, mốc/phiên công bố, người xác nhận và lịch kiểm tiếp.
- [ ] Không sửa số nguồn, xóa/reset hàng đợi hoặc cấp quyền rộng để ép bộ đối soát đạt.

## Tài liệu tham khảo

Các nguồn SAP dưới đây dùng để kiểm chứng khái niệm sản phẩm và giới hạn cấu hình. DT-06, số liệu, tên logic và phiếu nghiệm thu là tình huống học tập đã được cung cấp; không phải chứng từ SAP thật. Chọn tài liệu đúng edition/release và kiểm chứng tuyến thực trước khi áp dụng.

1. [SAP Learning — Configuring Document Reversal](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/configuring-document-reversal): phân biệt normal reversal với negative posting và các điều kiện cấu hình liên quan; không thay thế hợp đồng dấu của measure hoặc hướng dẫn thực hiện trên hệ thống của dự án.
2. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): record mode, serialization và sự phù hợp giữa bản ảnh với cách cập nhật BW/4HANA.
3. [SAP Learning — Working with ODP Context: CDS View-Based Extraction](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-odp-context-cds-view-based-extraction_f01df9a0-0e79-4d76-be38-d2cfac4dde42): CDC, mapping khóa và biểu diễn delete trong bối cảnh được mô tả.
4. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): tổ hợp kết nối, đích và load type; không suy mọi nguồn đều hỗ trợ delta.
5. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): cấu hình chạy, delta interval/schedule và ý nghĩa trạng thái theo thiết kế.
6. [SAP Help — Working with Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US): thao tác với run đang có và lưu ý pause/resume; không mặc định restart/reset tương đương tiếp tục an toàn.
7. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): theo dõi run/object và bằng chứng kỹ thuật; cần đối soát nghiệp vụ bổ sung.
8. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html): kiểm soát dữ liệu theo dòng ở Datasphere và thiết kế bảo vệ đường tiêu thụ.
