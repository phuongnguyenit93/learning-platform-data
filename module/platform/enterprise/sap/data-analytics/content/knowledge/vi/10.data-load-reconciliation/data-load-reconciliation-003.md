# Đếm bản ghi theo công ty, kỳ và loại chứng từ

> **Trọng tâm bài học:** thiết kế số kiểm soát bản ghi theo công ty, kỳ và loại chứng từ để nhận ra dữ liệu SAP bị thiếu, bị nhân hoặc bị phân loại sai sau một lượt nạp. **Nguyên tắc cốt lõi:** chỉ so hai số đếm khi cùng hạt, phạm vi quyền và biên dữ liệu; tổng tiền bằng nhau, tổng dòng bằng nhau hoặc một job thành công đều chưa chứng minh đúng tập chứng từ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt số dòng vật lý, số khóa dòng duy nhất, số chứng từ và số bản tin thay đổi.
2. Chốt hợp đồng đếm gồm công ty, năm–kỳ, loại nguồn, mức chi tiết, mốc đối chiếu và danh tính đọc.
3. Lập ma trận nguồn–đích có cả nhóm bị thiếu và nhóm xuất hiện ngoài dự kiến.
4. Phát hiện sai lệch bù trừ bằng tập khóa, số đếm theo dấu và số tiền theo từng nhóm.
5. Lập hồ sơ nghiệm thu giữ riêng kết quả trên fixture, bằng chứng lượt nạp và kiểm chứng quyền trên hệ thống thật.

## 1. Đếm cái gì trước khi hỏi có bao nhiêu bản ghi?

Một dashboard có thể hiện “4 bản ghi”, nhưng bốn bản ghi đó có thể là bốn dòng doanh thu, bốn chứng từ, bốn lần giao cùng một dòng hoặc bốn nhóm sau tổng hợp. Những cách đếm này không thay thế cho nhau. Trước khi viết `COUNT`, hãy điền một câu đầy đủ:

> Với phiên dữ liệu nào, danh tính nào, phạm vi công ty/kỳ nào và cấp hạt nào, cần có bao nhiêu đối tượng hợp lệ?

Trong bài này, đối tượng cần đối soát chính là **dòng doanh thu có dấu** của tình huống học tập DT-06. Đây không phải tổng số dòng của toàn bộ bút toán kế toán SAP. Một chứng từ thực có thể có nhiều khoản mục đối ứng, thuế hoặc khoản mục không thuộc chỉ tiêu doanh thu. Không lấy số dòng của một nguồn toàn bộ khoản mục rồi so thẳng với nguồn đã lọc riêng doanh thu.

### 1.1. Bốn đại lượng phải đặt tên riêng

| Đại lượng | Định nghĩa trong hợp đồng | Điều có thể phát hiện | Điều chưa chứng minh |
|---|---|---|---|
| `PhysicalRowCount` | Số hàng thật sự trong kết quả/bảng được kiểm tra | Dòng lặp, hàng phát sinh sau join | Mỗi hàng là một khóa hợp lệ |
| `DistinctLineKeyCount` | Số tổ hợp khóa dòng khác nhau, sau khi kiểm khóa không rỗng | Chênh giữa hàng vật lý và danh tính dòng | Các khóa đều thuộc đúng phạm vi và đúng giá trị |
| `DistinctDocumentCount` | Số tổ hợp khóa chứng từ khác nhau, bỏ phần khóa dòng | Mất/nhân chứng từ ở hạt tài liệu | Đủ mọi dòng trong từng chứng từ |
| `DeliveredEventCount` | Số bản tin/lần giao nhận trong luồng thay đổi | Retry, nhiều ảnh của cùng đối tượng, tải phát sinh | Số dòng hiện trạng ở đích hoặc số giao dịch mới |

Nếu mỗi chứng từ trong một fixture chỉ có một dòng doanh thu, số chứng từ có thể tình cờ bằng số dòng. Không biến sự trùng hợp đó thành thiết kế khóa. Nếu một hóa đơn thực có ba dòng doanh thu thì số chứng từ là một, số dòng doanh thu là ba. Khi mở rộng dữ liệu kiểm thử, phải kiểm tra được cả trường hợp này.

Số đếm raw/staging và số đếm hiện trạng cũng không bắt buộc bằng nhau. Một log giữ hai lần giao của cùng bản ảnh có thể có hai hàng hợp lệ; bảng hiện trạng chỉ nên có một biểu diễn phù hợp với hợp đồng. Ngược lại, tự xóa hàng raw để làm bằng số hiện trạng có thể làm mất bằng chứng phục hồi.

### 1.2. Không sửa dữ liệu bằng một phép DISTINCT

Giả sử kết quả có sáu hàng nhưng chỉ bốn khóa dòng. Đó là tín hiệu cần điều tra. Không giải quyết bằng `SELECT DISTINCT` trên một tập cột tiện chọn rồi tuyên bố đủ bốn dòng:

- Nếu bỏ khóa hoặc phiên, hai dòng nghiệp vụ hợp lệ có cùng tiền có thể bị gộp.
- Nếu cùng khóa nhưng khác amount, `DISTINCT` có thể vẫn giữ hai hàng mà không chỉ ra xung đột.
- Nếu mất một dòng và lặp một dòng khác, tổng hàng vật lý có thể vẫn đúng.
- Nếu join nhiều ngôn ngữ nhân mỗi dòng, cần sửa quan hệ và ngôn ngữ theo hợp đồng, không chia đôi số đếm.

Giữ quan sát đầu vào, tìm tầng phát sinh sai lệch, sửa mapping hoặc cách áp dụng thay đổi đã được duyệt rồi chạy lại bộ đối soát. Count là bằng chứng chẩn đoán, không phải công cụ tùy ý làm sạch nguồn.

## 2. Hợp đồng đếm theo ba chiều không được bỏ qua ngữ nghĩa

Một nhóm tối thiểu thường là `CompanyCode × YearPeriod × AccountingDocumentType`, nhưng chỉ ba nhãn này chưa đủ để triển khai. Cần xác định nguồn, hạt và ngữ nghĩa của từng nhãn trước.

### 2.1. Công ty là mã có nguồn gốc, không phải tên hiển thị

Giữ mã công ty và định danh hệ thống nguồn. Nếu hai hệ thống đều có công ty `1000`, không gộp chúng chỉ vì cùng chuỗi ký tự. Trong một hệ thống có nhiều client hoặc ledger và nguồn sử dụng chúng để phân biệt dòng, hợp đồng cũng phải giữ các chiều cần thiết đó.

Đừng join tên công ty rồi đếm theo tên mà không kiểm cardinality. Tên có thể thay đổi hoặc có nhiều bản theo ngôn ngữ. Bảng kiểm soát dùng mã ổn định; tên chỉ là phần giúp người nhận đọc hiểu. Khi cần hợp nhất nhiều mã vào một đơn vị quản trị, giữ cả mã gốc lẫn mapping đã duyệt và phiên hiệu lực.

### 2.2. “Kỳ” phải chỉ rõ là kỳ báo cáo hay kỳ tài chính nguồn

Ba trường hợp khác nhau:

1. **Tháng theo ngày hạch toán:** ví dụ khoảng ngày trong tháng 06/2026, với vai trò ngày và quy ước biên đã chốt.
2. **Năm/kỳ tài chính nguồn:** dùng năm, kỳ và lịch tài chính tương ứng. Không tự suy bằng `MONTH(PostingDate)` cho mọi công ty.
3. **Kỳ của lượt nạp:** khoảng thay đổi một lượt đọc. Đây không phải kỳ doanh thu của các chứng từ được đọc trong lượt đó.

Một dòng doanh thu tháng 6 được thu nhận vào tháng 7 vẫn có thể thuộc kỳ báo cáo tháng 6. Đưa nó vào kỳ nạp tháng 7 rồi gọi là doanh thu tháng 7 sẽ khiến count theo kỳ sai ngay cả khi tổng toàn bộ lịch sử đúng. Tương tự, kỳ đặc biệt không tự biến thành một tháng dương lịch mới.

DT-06 đã cho **kỳ báo cáo 06/2026 theo ngày hạch toán**, sổ 0L và mốc 18:00. Bài dùng khóa logic `ReportingPeriod=2026-06` cho phạm vi đó. Dữ liệu đề không cho mã fiscal year variant hay trường kỳ kế toán nguồn từng dòng; vì vậy không giả định đã kiểm chứng trường `FiscalPeriod=006` trên một hệ SAP thật. Khi yêu cầu nghiệm thu theo kỳ tài chính nguồn, phải bổ sung đúng trường/lịch và oracle trước khi ký phần đó.

### 2.3. Loại chứng từ nguồn khác dấu tiền và khác tham chiếu đảo

Trong hệ SAP cụ thể, hãy lấy loại chứng từ từ trường/nguồn đã được kiểm chứng, chẳng hạn trường mang ngữ nghĩa `AccountingDocumentType` khi object được sử dụng cung cấp. Phân biệt nó với loại đối tượng tham chiếu, loại khoản mục, trạng thái và vai trò bản gốc/bản đảo. Tên gần giống không chứng minh cùng ý nghĩa.

**DT-06 không cung cấp mã loại chứng từ SAP.** Không tự gán `DR`, `DG`, `SA` hoặc bất kỳ mã cấu hình nào cho bốn dòng. Dấu âm cũng không phải quy tắc suy ra mã loại. Vì vậy bài sử dụng hai phép kiểm tách riêng:

- **Loại nguồn:** `AccountingDocumentType` chưa có trong fixture, cả bốn dòng được giữ ở nhóm chẩn đoán `UNKNOWN_SOURCE_TYPE`. Kết luận là chưa nghiệm thu được chiều mã loại SAP, không phải nguồn thực có một loại tên như vậy.
- **Phân loại kiểm soát học tập:** từ tham chiếu đề đã cho, định nghĩa `ControlClass=ORIGINAL` cho INV-A, INV-B, INV-B2 và `ControlClass=REVERSAL` cho Đảo INV-A. Hai nhãn này chỉ phục vụ oracle của bài, không thay trường loại nguồn và không khẳng định cấu hình SAP.

Không xóa nhóm UNKNOWN để số theo loại trông sạch. Nếu loại nguồn là trường bắt buộc của báo cáo triển khai, thiếu nó là một cổng chưa đạt. Người phát triển cần mapping nguồn có thẩm quyền, còn người nghiệp vụ xác nhận ý nghĩa; không để người viết SQL tự đoán.

### 2.4. Mẫu hợp đồng có thể bàn giao

```text
ControlContract: ROWCOUNT-DT06-V1
Product: CURRENT_REVENUE_LINES, không phải delivery log
SourceSystem: S1
LedgerScope: 0L
BusinessPeriod: 06/2026 theo ngày hạch toán
ComparisonBoundary: 30/06/2026 18:00, múi giờ Việt Nam
LineKey: SourceSystem + CompanyCode + FiscalYear + Document + Line
DocumentKey: SourceSystem + CompanyCode + FiscalYear + Document
Amount: giá trị doanh thu có dấu, đơn vị triệu VND
RequiredCompaniesForU_AB: A, B
SourceTypeStatus: NOT_PROVIDED_IN_FIXTURE
ControlClassPolicy: tham chiếu INV/Đảo INV theo bảng oracle của bài
ExpectedCurrentRows: 4
ExpectedDistinctLineKeys: 4
ExpectedSignedAmount: 120
```

Khóa dòng trên đúng theo dữ kiện DT-06 trong phạm vi cố định sổ 0L. Nếu nguồn thật có hạt khác hoặc nhiều ledger, mở rộng khóa theo metadata đã xác minh; không sao chép khóa mẫu rồi bỏ chiều khiến hai dòng thực đè lên nhau. Ngược lại, không thêm `AttemptId` vào khóa hiện trạng để mỗi lần retry biến thành một dòng doanh thu mới.

## 3. Ví dụ hoàn chỉnh: tổng 120 che ba dòng thiếu

### 3.1. Nguồn và lịch đọc của DT-06

Tất cả dòng đã ghi sổ, cùng tiền VND, không có thuế hoặc quy đổi tỷ giá. Số âm đã nằm trong amount, không đổi dấu thêm lần nữa. Đơn vị tiền của mọi bảng DT-06 bên dưới là **triệu đồng**.

| Khóa ngắn | Công ty | Năm tài chính | Chứng từ/dòng | Giờ ghi sổ 30/06/2026 | Tham chiếu | Amount | Lượt dự kiến | ControlClass học tập |
|---|---|---|---|---|---|---:|---|---|
| K1 | A | 2026 | 61001/10 | 16:20 | INV-A | 120 | L1 | ORIGINAL |
| K2 | A | 2026 | 61002/10 | 17:15 | Đảo INV-A | -120 | L2 | REVERSAL |
| K3 | B | 2026 | 62001/10 | 17:40 | INV-B | 75 | L3 | ORIGINAL |
| K4 | B | 2026 | 62002/10 | 17:50 | INV-B2 | 45 | L3 | ORIGINAL |

Mọi khóa còn có hệ thống S1 như hợp đồng. L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng điều kiện loại số âm làm mất K2. L3 đọc sau 17:30 đến hết 18:00 bị bỏ qua khi tác vụ dừng. Trước sửa, hiện trạng đích chỉ có K1.

Những khoảng giờ này mô tả nhật ký thử của tình huống. Chúng không phải chỉ dẫn dùng giờ ghi sổ làm watermark tùy ý cho một nguồn SAP. Khi áp dụng thật, điểm đọc, subscription hoặc token tiếp tục phải theo cơ chế nguồn–consumer được hỗ trợ.

### 3.2. Đếm nguồn và đích trước sửa

| Phạm vi U-AB, cùng biên 18:00 | Dòng nguồn | Khóa dòng nguồn | Dòng đích trước sửa | Khóa dòng đích | Delta dòng, đích trừ nguồn | Tiền nguồn | Tiền đích | Delta tiền |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A, 2026-06 | 2 | 2 | 1 | 1 | -1 | 0 | 120 | 120 |
| B, 2026-06 | 2 | 2 | 0 | 0 | -2 | 120 | 0 | -120 |
| Tổng | 4 | 4 | 1 | 1 | -3 | 120 | 120 | 0 |

Đây là lỗi điển hình của nghiệm thu chỉ nhìn tổng tiền: chênh tiền A là +120, B là -120 nên tổng delta bằng 0. Count chỉ ra ba hàng còn thiếu, nhưng chưa tự chỉ ra vì sao. Nhật ký L2/L3 mới nối được lỗi loại âm và lỗi bỏ lượt.

B có `0 dòng đích` vì đã kiểm tra đúng hiện trạng đích trong phạm vi này; điều đó khác với “chưa đọc được đích” hoặc “không có quyền”. Nếu truy vấn lỗi, ghi `NOT_OBSERVED`, không điền số 0 cho dễ so sánh.

### 3.3. Ma trận công ty × kỳ × phân loại kiểm soát

| Công ty | ReportingPeriod | ControlClass | Nguồn | Đích trước | Delta count | Đích sau đúng | Khóa cần có |
|---|---|---|---:|---:|---:|---:|---|
| A | 2026-06 | ORIGINAL | 1 | 1 | 0 | 1 | K1 |
| A | 2026-06 | REVERSAL | 1 | 0 | -1 | 1 | K2 |
| B | 2026-06 | ORIGINAL | 2 | 0 | -2 | 2 | K3, K4 |
| B | 2026-06 | REVERSAL | 0 | 0 | 0 | 0 | Không có trong fixture |

Hàng B/REVERSAL là nhóm kỳ vọng bằng 0 của ma trận học tập, không phải bằng chứng hệ thống B không bao giờ có chứng từ đảo. Nó giúp kiểm cả ca xuất hiện ngoài dự kiến. Không tạo thêm một bản đảo ở B để bảng “đều”.

Với **loại nguồn chưa được cung cấp**, bảng riêng chỉ có:

| Công ty | Kỳ báo cáo | Nhóm chất lượng loại nguồn | Số dòng nguồn | Quyết định |
|---|---|---|---:|---|
| A | 2026-06 | UNKNOWN_SOURCE_TYPE | 2 | Chưa kiểm chứng mã loại SAP |
| B | 2026-06 | UNKNOWN_SOURCE_TYPE | 2 | Chưa kiểm chứng mã loại SAP |

Hai bảng có mục đích khác nhau. Có thể PASS phép tính count theo ControlClass của fixture nhưng vẫn `NOT_TESTED`/chưa đủ dữ kiện cho `AccountingDocumentType` thực. Ghi rõ giới hạn này trong hồ sơ, không thay tiêu đề cột ControlClass thành DocumentType sau khi đã tính xong.

### 3.4. Tiến trình sửa phải kiểm từng trạng thái

| Trạng thái độc lập theo tiến trình chuẩn | Tập khóa hiện trạng | Số dòng | Số khóa | Tổng dương | Tổng âm | Thuần | A/B |
|---|---|---:|---:|---:|---:|---:|---|
| Trước sửa | K1 | 1 | 1 | 120 | 0 | 120 | 120/0 |
| Khôi phục đúng L2 | K1, K2 | 2 | 2 | 120 | -120 | 0 | 0/0 |
| Khôi phục đúng L3 sau L2 | K1, K2, K3, K4 | 4 | 4 | 240 | -120 | 120 | 0/120 |
| Phát lại cùng phạm vi sau khi đã đủ | Vẫn K1–K4 | 4 | 4 | 240 | -120 | 120 | 0/120 |

Sau L2, tổng bằng 0 là trạng thái trung gian đúng cho phần đã khôi phục nhưng chưa đủ phạm vi 18:00 vì B còn thiếu. Không phát hành 0 như số cuối. Sau L3, tiền ròng trở lại 120, nhưng bằng chứng tốt hơn trước sửa: bốn khóa, công ty đúng, dấu đúng và không lặp khi chạy lại.

### 3.5. Vì sao cần nhiều lớp số kiểm soát?

Các ca dưới đây **độc lập**, mỗi ca bắt đầu từ bộ đúng K1–K4, trừ khi ghi khác. Không cộng các delta của chúng thành một tổng lỗi.

| Ca lỗi | Kết quả đích | Dòng vật lý/khóa khác nhau | Tiền thuần | Kiểm soát bắt lỗi |
|---|---|---|---:|---|
| E1: mất K2 | K1, K3, K4 | 3/3 | 240 | A thiếu REVERSAL; tiền A sai |
| E2: mất K1 và K2 | Chỉ K3, K4 | 2/2 | 120 | Tổng tiền đúng nhưng A thiếu hai khóa, tổng dương/âm sai |
| E3: lặp K1 và K2 thêm một lần | K1, K2, K3, K4, K1, K2 | 6/4 | 120 | Count vật lý, count theo lớp và multiplicity theo khóa |
| E4: mất K4, lặp K3 thay thế | K1, K2, K3, K3 | 4/3 | 150 | Tổng dòng đúng nhưng distinct sai, thiếu K4 và lặp K3 |
| E5: K3 thành 45, K4 thành 75 | Đủ K1–K4, số B bị hoán đổi | 4/4 | 120 | Count, nhóm và tổng đều có thể đúng; phải so amount từng khóa |
| E6: K2 gắn sai ControlClass thành ORIGINAL | Đủ bốn khóa, amount đúng | 4/4 | 120 | A/ORIGINAL=2, A/REVERSAL=0; nhóm phân loại lệch |
| E7: K4 bị gắn ReportingPeriod=2026-07 | Đủ bốn khóa trong toàn bảng | 4/4 | 120 toàn bộ | Kỳ06 chỉ ba dòng/75; kỳ07 xuất hiện dòng/45 ngoài oracle |
| E8: join text hai ngôn ngữ cho mọi dòng | Mỗi khóa xuất hiện hai lần | 8/4 | 240 | So count trước/sau join, cardinality, ngôn ngữ |

Ở E3, tổng dương là 360 và tổng âm -240 nên tiền thuần vẫn 120. Count chứng từ duy nhất vẫn là bốn; vì vậy chỉ đếm distinct chứng từ cũng bỏ lọt việc lặp hàng. Ở E5, ngay cả đủ khóa và đúng nhóm chưa đủ; so sánh field theo khóa là cổng cuối cần thiết, không phải lựa chọn trang trí.

## 4. Truy vấn kiểm soát có thể kiểm tra độc lập

Các tên bảng/cột dưới đây là **mô hình logic học tập**, không phải object SAP đã tồn tại. Không có câu lệnh ghi hoặc sửa dữ liệu. Khi triển khai, thay bằng nguồn và view hiện trạng được phép đọc, có cùng hạt và hợp đồng. SQL mẫu theo phong cách SAP HANA; cần kiểm tra cú pháp/kiểu dữ liệu ở phiên bản dùng thật trước khi tích hợp.

### 4.1. Fixture SQL tự chứa cho count theo công ty/kỳ/lớp

`UNION ALL` ở phần dữ liệu giữ nguyên các dòng. `UNION` không phù hợp để nạp fixture có chủ đích kiểm hàng lặp vì có thể loại mất bằng chứng. Cột SourceType giữ `NULL` vì đề không cấp mã loại SAP; ControlClass là mapping học tập đã công bố.

```sql
WITH source_rows AS (
    SELECT 'S1' AS SourceSystem, 'A' AS CompanyCode,
           '2026' AS FiscalYear, '61001' AS DocumentNo, '10' AS LineNo,
           '2026-06' AS ReportingPeriod,
           CAST(NULL AS NVARCHAR(10)) AS SourceType,
           'ORIGINAL' AS ControlClass,
           CAST(120 AS DECIMAL(18,2)) AS SignedAmount
      FROM DUMMY
    UNION ALL
    SELECT 'S1', 'A', '2026', '61002', '10', '2026-06',
           CAST(NULL AS NVARCHAR(10)), 'REVERSAL', -120 FROM DUMMY
    UNION ALL
    SELECT 'S1', 'B', '2026', '62001', '10', '2026-06',
           CAST(NULL AS NVARCHAR(10)), 'ORIGINAL', 75 FROM DUMMY
    UNION ALL
    SELECT 'S1', 'B', '2026', '62002', '10', '2026-06',
           CAST(NULL AS NVARCHAR(10)), 'ORIGINAL', 45 FROM DUMMY
), compared_rows AS (
    SELECT 'SOURCE' AS MetricSide, s.* FROM source_rows s
    UNION ALL
    SELECT 'TARGET_BEFORE', s.* FROM source_rows s
     WHERE CompanyCode = 'A' AND DocumentNo = '61001'
    UNION ALL
    SELECT 'TARGET_AFTER', s.* FROM source_rows s
)
SELECT MetricSide, CompanyCode, ReportingPeriod, ControlClass,
       COUNT(*) AS PhysicalRows,
       COUNT(SourceType) AS RowsWithKnownSourceType,
       SUM(CASE WHEN SignedAmount > 0 THEN 1 ELSE 0 END) AS PositiveRows,
       SUM(CASE WHEN SignedAmount < 0 THEN 1 ELSE 0 END) AS NegativeRows,
       SUM(CASE WHEN SignedAmount = 0 THEN 1 ELSE 0 END) AS ZeroRows,
       SUM(SignedAmount) AS NetMillionVND
  FROM compared_rows
 GROUP BY MetricSide, CompanyCode, ReportingPeriod, ControlClass
 ORDER BY MetricSide, CompanyCode, ReportingPeriod, ControlClass;
```

Ở SOURCE và TARGET_AFTER, kết quả có A/ORIGINAL một dòng/120; A/REVERSAL một dòng/-120; B/ORIGINAL hai dòng/120. TARGET_BEFORE chỉ có A/ORIGINAL một dòng/120. `RowsWithKnownSourceType` bằng 0 trong mọi nhóm của fixture, không có nghĩa nhóm có 0 bản ghi. Đó chính là lý do không dùng `COUNT(SourceType)` thay cho số hàng.

Truy vấn này không phát ra hàng B/REVERSAL=0 và không tự phát ra nhóm B hoàn toàn thiếu ở TARGET_BEFORE. Để so ma trận đủ nhóm, cần khung nhóm kỳ vọng hoặc hợp của các nhóm nguồn và đích. Không kết luận “không có dòng chênh” từ một phép inner join đã làm mất nhóm thiếu.

### 4.2. Count khóa mà không ghép chuỗi tùy tiện

Với bảng logic `RECON_CURRENT`, kiểm khóa rỗng trước. Chuỗi trắng cần được xử lý theo kiểu và quy tắc mã của nguồn; không bỏ số 0 đầu hoặc ép số tùy ý.

```sql
SELECT
    COUNT(*) AS PhysicalRows,
    SUM(CASE WHEN SourceSystem IS NULL OR TRIM(SourceSystem) = ''
                   OR CompanyCode IS NULL OR TRIM(CompanyCode) = ''
                   OR FiscalYear IS NULL OR TRIM(FiscalYear) = ''
                   OR DocumentNo IS NULL OR TRIM(DocumentNo) = ''
                   OR LineNo IS NULL OR TRIM(LineNo) = ''
             THEN 1 ELSE 0 END) AS InvalidKeyRows
  FROM RECON_CURRENT;
```

Đếm tổ hợp khóa bằng một subquery nhóm đầy đủ cột; việc đếm này là phép đo, không sửa bảng gốc:

```sql
SELECT COUNT(*) AS DistinctLineKeyCount
  FROM (
       SELECT SourceSystem, CompanyCode, FiscalYear, DocumentNo, LineNo
         FROM RECON_CURRENT
        GROUP BY SourceSystem, CompanyCode, FiscalYear, DocumentNo, LineNo
       ) k;
```

Nếu `InvalidKeyRows > 0`, đếm distinct trên tập có khóa rỗng không được dùng để chứng nhận đủ danh tính. Giữ count tổng, count lỗi và quyết định chặn; không âm thầm loại lỗi rồi lấy tập còn lại làm nguồn đầy đủ. Muốn count chứng từ, dùng riêng bốn cột khóa chứng từ theo hợp đồng. Không gọi count một cột `DocumentNo` là count khóa toàn cục.

Tránh `COUNT(DISTINCT CompanyCode || DocumentNo || LineNo)` không có encoding rõ ràng. Các tổ hợp khác nhau có thể sinh chuỗi giống nhau, giá trị null có thể gây hành vi ngoài ý muốn và chuyển kiểu có thể mất số 0 đầu. Dù chọn cơ chế hash/encoding ở triển khai thật, vẫn cần kiểm khóa gốc và có khả năng truy vết va chạm/lỗi mapping.

### 4.3. Ma trận đủ nhóm phải giữ cả nguồn và đích

Ví dụ sau giả định hai view kiểm soát `SRC_GROUP_COUNTS` và `TGT_GROUP_COUNTS` đã được tính trên cùng biên và cùng scope. Các khóa nhóm trong hai view phải hợp lệ, không-null; các dòng thiếu chiều đã được ghi riêng thành lỗi chất lượng, chưa được ký đạt. Mỗi view có đúng một hàng cho một nhóm.

```sql
WITH group_keys AS (
    SELECT SourceSystem, CompanyCode, ReportingPeriod, ControlClass
      FROM SRC_GROUP_COUNTS
    UNION
    SELECT SourceSystem, CompanyCode, ReportingPeriod, ControlClass
      FROM TGT_GROUP_COUNTS
)
SELECT k.SourceSystem, k.CompanyCode, k.ReportingPeriod, k.ControlClass,
       COALESCE(s.RowCount, 0) AS SourceRows,
       COALESCE(t.RowCount, 0) AS TargetRows,
       COALESCE(t.RowCount, 0) - COALESCE(s.RowCount, 0) AS DeltaRows
  FROM group_keys k
  LEFT JOIN SRC_GROUP_COUNTS s
    ON s.SourceSystem = k.SourceSystem
   AND s.CompanyCode = k.CompanyCode
   AND s.ReportingPeriod = k.ReportingPeriod
   AND s.ControlClass = k.ControlClass
  LEFT JOIN TGT_GROUP_COUNTS t
    ON t.SourceSystem = k.SourceSystem
   AND t.CompanyCode = k.CompanyCode
   AND t.ReportingPeriod = k.ReportingPeriod
   AND t.ControlClass = k.ControlClass
 ORDER BY k.SourceSystem, k.CompanyCode, k.ReportingPeriod, k.ControlClass;
```

`UNION` ở đây hợp lý vì đang tạo **danh mục khóa nhóm**, không hợp nhất bản ghi doanh thu. `COALESCE(...,0)` cũng chỉ diễn giải “nhóm không xuất hiện trong kết quả đã được đọc thành công”. Nó không biến query lỗi, thiếu quyền, metadata chưa biết hoặc một nguồn chưa đọc thành số 0. Trạng thái quan sát phải được kiểm trước khi chạy phép so này.

Nếu cần cả những nhóm bằng 0 ở cả hai bên như B/REVERSAL, bổ sung một danh mục nhóm dự kiến được duyệt. Không tạo mọi tích Descartes của công ty/kỳ/loại rồi suy rằng mọi tổ hợp đều là nghiệp vụ hợp lệ. Mỗi hàng zero-expectation cần phạm vi, lý do và thời hạn áp dụng.

### 4.4. Từ nhóm lệch xuống khóa và field

Count nhóm cho biết nên điều tra ở đâu; bước tiếp theo là so đầy đủ khóa giữa hai tập cùng scope:

- Khóa chỉ có ở nguồn: ứng viên dòng thiếu.
- Khóa chỉ có ở đích: dòng ngoài phạm vi, dòng cũ chưa bị loại đúng semantics hoặc dữ liệu sai.
- Cùng khóa nhưng multiplicity khác 1: ứng viên trùng/xung đột.
- Cùng đầy đủ khóa và multiplicity nhưng khác kỳ báo cáo, loại hay amount: lỗi field/mapping hoặc chưa căn cùng phiên. Mã công ty là một phần của khóa; nếu mã này đổi thì phải biểu hiện thành khóa thiếu/thừa, không gọi là hai dòng cùng khóa.

Không join chỉ `DocumentNo` rồi so amount vì số chứng từ có thể lặp giữa công ty/năm/hệ. Không dùng `SUM(DISTINCT SignedAmount)` để xử lý trùng: nó phân biệt giá trị tiền, không phân biệt hai dòng hợp lệ cùng số tiền. Trong ca E5, phải nhận được hai delta có dấu theo khóa: K3 là -30, K4 là +30. Tổng delta=0 không xóa hai sai lệch đó.

## 5. Đặt count vào đường dữ liệu SAP đúng tầng

### 5.1. CDS hoặc API nguồn: chọn đúng object và hạt

Tài liệu SAP phân biệt các view và API có mục đích khác nhau, với thuộc tính như công ty, năm tài chính, kỳ hoặc loại chứng từ. Có trường cần không đồng nghĩa object đó được phép dùng cho mọi kiểu trích xuất. Kiểm `ObjectModel.supportedCapabilities`, trạng thái phát hành và khả năng của đúng nguồn–đích–mode trước khi lấy một view value help làm nguồn thu nhận dòng doanh thu.

Hồ sơ mapping phải ghi được:

```text
Business meaning -> actual source object.field -> target field
Company -> mã công ty của đúng hệ/client -> CompanyCode
Period -> vai trò ngày hoặc fiscal key/lịch đã chốt -> ReportingPeriod/SourceFiscalKey
Document type -> trường loại đã xác minh -> SourceAccountingDocumentType
Control class -> mapping nghiệp vụ có phiên -> ControlClass
Line key -> đầy đủ cột theo hạt nguồn -> CurrentLineKey
```

Bảng này là mẫu yêu cầu, không phải tuyên bố các field trong SQL học tập có sẵn cùng tên trên SAP. Phải kiểm các alias gần nghĩa, trường deprecated và kiểu dữ liệu đúng edition/release. Nếu lấy thêm loại ở header, kiểm một header đúng cho mỗi khóa chứng từ; nối sai năm/công ty có thể làm nhân cả count lẫn tiền.

### 5.2. Raw, sau biến đổi, hiện trạng và báo cáo

Cùng một lượt L2 có thể có các số khác nhau nhưng giải thích được:

| Tầng trong phép thử L2 lỗi | Quan sát | Cách diễn giải |
|---|---|---|
| Nguồn của phạm vi L2 | K2 tồn tại, một dòng/-120 | Đây là oracle nguồn, không phải số consumer đã đọc |
| Raw nếu đã có bằng chứng đọc K2 | Một payload liên quan K2 | Đã nhận được dữ liệu; còn phải đọc semantics payload |
| Sau quy tắc loại âm cũ | Không có K2 được đưa tiếp | Lỗi biến đổi có thể giải thích, không gọi nguồn thiếu |
| Hiện trạng sau L1 và L2 lỗi | Chỉ K1, một dòng/120 | Bằng tổng toàn nguồn18:00 nhưng thiếu ba khóa |
| Báo cáo của U-A | Một dòng/120 trước sửa | Cần đối chiếu về hiện trạng và quyền, không chỉ cache |

Nếu chưa có raw/log cho một tầng, ghi chưa quan sát, không suy từ tầng sau. Với L3 bị bỏ qua, `ExpectedRows=2` đến từ oracle nguồn; `ActualReadRows` chưa được chứng minh không nên tùy ý điền 2 chỉ vì nguồn có hai dòng. Ghi trạng thái lượt không thực hiện cùng bằng chứng dừng.

Trong SAP Datasphere, monitor có thông tin run, messages và metrics tùy loại flow/trạng thái. Tài liệu nêu count nguồn/đích của những lần chạy thành công trong phạm vi metrics được hỗ trợ; một số metrics không có sẵn cho historical run hoặc lượt tối ưu. Vì vậy phải lưu bằng chứng cần thiết đúng lúc, ghi loại metric và đối tượng được đếm. Thiếu metric không tự là 0; metric tốt không tự là count nghiệp vụ theo công ty/kỳ/loại.

### 5.3. BW/4HANA, Datasphere và SAC không dùng một count mặc định

- **BW/4HANA:** phân biệt record của request/thay đổi với record ở đối tượng hiện trạng và dòng kết quả query. Chốt field năm/kỳ và loại có được bảo toàn qua biến đổi, tổng hợp hay không. Không lấy số request record làm số chứng từ.
- **Datasphere:** chốt đang đếm bảng raw, bảng hiện trạng, view trước/sau join hay kết quả analytical model. Mỗi chuyển đổi hạt phải có quy tắc giải thích. Đọc metadata/monitor của đúng loại flow thay vì suy từ tên “replication”.
- **SAC:** xác định live hay import, model và phiên dữ liệu, filter/story/widget và quyền. Count của bảng hiển thị có phân trang hoặc chỉ hiện Top N không đại diện toàn phạm vi. Không SUM một cột count đã được lặp qua nhiều chiều sau join.

Đây là các cổng kiểm chứng theo tầng, không phải bảo đảm mọi model hỗ trợ cùng biểu thức COUNT hay cùng tính chất cộng được. Nếu query engine trả distinct count không cộng được theo chiều đang xem, hãy tính đúng ở scope cuối cần kiểm và so oracle, không cộng subtotal để đoán grand total.

### 5.4. Quyền là một phần của mẫu số cần có

Với trạng thái đã khôi phục đúng DT-06:

| Danh tính học tập | Tập được phép | Dòng/khóa | Tiền thuần | Kết luận về số 0 |
|---|---|---|---:|---|
| U-A | K1, K2 | 2/2 | 0 | Có hai dòng bù trừ, không phải tập rỗng |
| U-B | K3, K4 | 2/2 | 120 | Không được dùng số này để suy quyền A |
| U-AB | K1–K4 | 4/4 | 120 | Có quyền toàn phạm vi fixture |
| U-0 | Không được đọc chi tiết hoặc tổng | Không trả dữ liệu/tổng trái phép | Không công bố | Ca từ chối đúng, không giả thành báo cáo0 |

ABAP CDS có cơ chế hạn chế đọc theo access control trong các đường truy cập tương ứng. Tuy nhiên quyền thực tế phụ thuộc tuyến và danh tính; bản sao ở đích không mặc nhiên có đúng giới hạn của nguồn. Thử trực tiếp report, drill-down, filter và export bằng danh tính dự kiến. Không lấy tài khoản quản trị để ký thay U-A/U-B và không chia sẻ raw rộng quyền trong hồ sơ gửi người không được đọc.

Count cũng có thể là thông tin ngoài quyền. Việc ẩn chi tiết công ty B nhưng cho U-A xem total toàn A+B không thuộc hợp đồng DT-06. Nếu doanh nghiệp muốn công bố tổng rộng hơn, cần thiết kế và phê duyệt riêng, không tự thêm ngoại lệ để sửa khác số.

## 6. Hồ sơ nghiệm thu đầu-cuối và bộ thử bác bỏ

### 6.1. Luồng kiểm soát

```mermaid
flowchart TD
    A["Chốt hạt và hợp đồng count"] --> B["Chốt biên nguồn và danh tính"]
    B --> C["Giữ oracle dòng cùng scope"]
    C --> D["Kiểm khóa và chiều nhóm bắt buộc"]
    D --> E{"Có dữ kiện thiếu hoặc lỗi đọc?"}
    E -- Có --> F["HOLD, giữ lỗi và chủ xử lý"]
    E -- Không --> G["Đếm vật lý, khóa, chứng từ"]
    G --> H["So công ty x kỳ x loại đã xác minh"]
    H --> I["So tập khóa, dấu, tiền và field"]
    I --> J{"Đủ bằng chứng đúng phạm vi?"}
    J -- Không --> K["Khoanh tầng lỗi, sửa và retest"]
    K --> D
    J -- Có --> L["Thử replay và quyền tiêu thụ"]
    L --> M["Lập kết luận có giới hạn"]
```

Sơ đồ không yêu cầu mọi count phải bằng nhau ở mọi tầng. Nó yêu cầu mỗi thay đổi count có hạt và lý do rõ, còn sản phẩm được nghiệm thu phải khớp oracle của chính nó.

### 6.2. Bốn quyết định thiết kế trong hồ sơ mẫu

1. **Đếm dòng hiện trạng và khóa riêng.** E3 có 6/4 nhưng net vẫn120; một số đếm duy nhất không chỉ ra được duplication. Log giao nhận vẫn giữ các attempt để điều tra.
2. **Công ty/kỳ/lớp là nhóm điều tra, không thay khóa.** E5 giữ mọi count nhóm nhưng đổi tiền giữa K3/K4. Giữ phép so field theo khóa để không ký nhầm.
3. **Giữ nhóm chưa biết thay vì suy mã loại.** DT-06 không có loại SAP; ghi khoảng trống là cách trung thực duy nhất. ControlClass có oracle riêng và không được dùng để lấp SourceType.
4. **Chỉ công bố cùng biên và đúng danh tính.** Rút nguồn mới hơn để so đích cũ hoặc dùng U-AB ký thay U-A có thể tạo một kết quả “khớp” không trả lời câu hỏi nghiệm thu.

### 6.3. Các cổng và đầu ra cụ thể

Các quan sát sau là **mô phỏng trên fixture**, không phải nhật ký đã chạy ở SAP. Vai trò người xác nhận là phân công học tập, không phải role sản phẩm mặc định.

| Cổng | Given và When | Đầu ra bắt buộc | Quan sát mô phỏng và quyết định |
|---|---|---|---|
| G1 | Đọc nguồn đã chốt18:00, U-AB | K1–K4, bốn khóa, kỳ báo cáo06/2026 | Đủ bốn khóa; PASS oracle fixture |
| G2 | Đếm đích trước sửa | A1/B0; nhóm REVERSAL A thiếu1, ORIGINAL B thiếu2 | Đích chỉ K1; FAIL completeness dù net120 |
| G3 | Theo log L2/L3 | Phân biệt bị loại bởi filter với chưa hoàn tất lượt | L2 thiếu K2 do loại âm, L3 bị bỏ qua; giữ hai nguyên nhân, chưa công bố |
| G4 | Sửa quy tắc và khôi phục đúng L2 | K1/K2, hai khóa, net0 | PASS phần L2, HOLD toàn biên18:00 vì thiếu B |
| G5 | Khôi phục đúng L3, so cùng oracle | Bốn dòng/bốn khóa, A0/B120, dương240/âm-120 | PASS count/tiền/khóa fixture sau đủ ba lượt |
| G6 | Nhận lại cùng phạm vi bằng semantics đã chọn | Vẫn bốn dòng, các amount120/-120/75/45 không đổi | PASS replay fixture; không suy mọi dạng sự cố đều đã thử |
| G7 | Đọc report/export U-A/U-B/U-AB/U-0 | Đúng ma trận quyền mục5.4 | Có oracle cho từng người; runtime thực vẫn NOT_TESTED nếu chưa chạy |
| G8 | Xét chiều SourceAccountingDocumentType | Mã loại và mapping có thẩm quyền nếu đây là yêu cầu bắt buộc | Fixture thiếu mã; chưa ký chiều loại SAP, không đổi UNKNOWN thành ORIGINAL |

Nhánh retest độc lập: nếu G5 đủ bốn khóa/net120 nhưng K3=45 và K4=75, ghi FAIL field và lưu hai delta -30/+30. Sau khi sửa mapping ở tầng gây lỗi rồi nạp lại cùng biên theo thủ tục đã duyệt, retest phải cho K3=75/K4=45 và không còn khác field. Không chỉ chụp lại total120 để đóng lỗi.

Bảng ghi nhận dưới đây bổ sung hai vòng lỗi–sửa–retest **độc lập**, luôn bắt đầu lại từ fixture chuẩn; không áp dụng E3 rồi cộng tiếp E6. Đây là kết quả kỳ vọng để người học tái tính, không phải bằng chứng đã vận hành một hệ SAP.

| Vòng thử | Quan sát trước sửa | Sửa tại đúng tầng và điều kiện retest | Kết quả phải đạt và giới hạn ký |
|---|---|---|---|
| COUNT-R1 lỗi E3 | Sáu dòng vật lý/bốn khóa; dương360, âm-240, net120; A/ORIGINAL=2, A/REVERSAL=2 | Xác định chỗ làm lặp K1/K2; sửa cardinality hoặc cách áp dụng bản ghi theo nguyên nhân được chứng minh, không xóa tùy ý log giao nhận | FAIL dù distinct chứng từ và net vẫn khớp; lưu multiplicity=2 của K1/K2 |
| COUNT-R1-R | Đọc lại cùng biên sau sửa E3 | So cả tập khóa, số lần xuất hiện và amount theo khóa | Bốn dòng/bốn khóa; mỗi khóa một dòng; dương240, âm-120, net120; A/ORIGINAL=1, A/REVERSAL=1, B/ORIGINAL=2, B/REVERSAL=0; PASS kiểm trùng của fixture |
| COUNT-R2 lỗi E6 | Bốn dòng/bốn khóa, net120 nhưng A/ORIGINAL=2, A/REVERSAL=0 | Giữ nguyên khóa và tiền; sửa quy tắc ControlClass bằng tham chiếu gốc/đảo của bài, không suy loại SAP từ dấu tiền | FAIL lớp kiểm soát dù count tổng và tiền đều đúng; ghi K2 bị phân loại sai |
| COUNT-R2-R | Đọc lại cùng biên sau sửa E6 | So K2 là REVERSAL và kiểm lại đủ bốn nhóm dự kiến | A/ORIGINAL=1, A/REVERSAL=1, B/ORIGINAL=2, B/REVERSAL=0; bốn dòng/bốn khóa, net120; chỉ PASS ControlClass, SourceAccountingDocumentType vẫn NULL ở cả bốn dòng và chưa được ký |

Nhánh thiếu loại: nếu dự án bổ sung cột loại thực, phải có bảng mapping/metadata/phiên và oracle được xác nhận cho chính nguồn đó; chạy lại ma trận theo **SourceAccountingDocumentType**, đồng thời giữ được tổng bốn dòng và đủ khóa. Không tự đưa mã vào fixture gốc rồi coi đó là bằng chứng đã quan sát từ SAP.

Kết luận mẫu `ROWCOUNT-DT06-V1/18H`: PASS phép tính theo công ty/kỳ báo cáo/ControlClass và thiết kế retest sau khi đủ K1–K4. Chưa chứng nhận runtime SAP, hiệu năng, loại chứng từ nguồn chưa được cung cấp hoặc kỳ tài chính nguồn chưa xác minh. Nghiệp vụ xác nhận công thức và số công ty; phát triển bàn giao khóa/mapping và quy ước bản đảo; phân tích giữ oracle/đối soát/thử quyền; vận hành giữ log từng lượt, điểm dừng, lần chạy bù, lịch tiếp theo và thời điểm công bố lại. Không đổi nhãn fixture PASS thành phê duyệt production.

### 6.4. Ma trận ca độc lập tối thiểu

| Ca | Biến đổi hoặc điều kiện thử | Kết quả mong đợi có thể kiểm lại |
|---|---|---|
| T01 | Nguồn chuẩn, U-AB, biên18:00 | Bốn dòng/bốn khóa, A2/B2, net120 |
| T02 | Đích trước sửa chỉ K1 | Một dòng, thiếu K2/K3/K4; delta count -3 |
| T03 | Khôi phục riêng L2 | Hai dòng, A0/B0, net0; chưa được công bố toàn biên |
| T04 | Khôi phục L3 sau L2 | Bốn dòng, A0/B120, dương240/âm-120 |
| T05 | Mất K1/K2 đồng thời | Hai dòng/net120; FAIL count và tập khóa |
| T06 | Lặp K1/K2 thêm lần | Sáu dòng/bốn khóa, net120, dương360/âm-240; FAIL |
| T07 | Mất K4 và lặp K3 | Bốn dòng/ba khóa, net150; FAIL multiplicity và thiếu khóa |
| T08 | Hoán amount K3/K4 | Bốn dòng/bốn khóa, nhóm vẫn khớp; FAIL hai field amount |
| T09 | K2 ControlClass sai ORIGINAL | A/ORIGINAL2, A/REVERSAL0; FAIL mapping lớp |
| T10 | K4 gắn kỳ báo cáo07/2026 | Kỳ06 ba dòng/net75, kỳ07 một dòng/net45; FAIL phân kỳ |
| T11 | SourceType vẫn null như fixture | COUNT(*)4, COUNT(SourceType)0; không kết luận không có bản ghi |
| T12 | Một thành phần khóa của K4 bị rỗng | Giữ hàng lỗi; FAIL identity, không ký bằng distinct còn lại |
| T13 | Join text hai ngôn ngữ mọi dòng | Tám hàng/bốn khóa, net240; FAIL cardinality |
| T14 | So nhóm bằng inner join, B thiếu toàn bộ | Bộ kiểm phải phát hiện nhóm B bị mất; không chấp nhận bảng chỉ có A |
| T15 | Replay sau trạng thái đúng | Vẫn bốn hàng/bốn khóa và từng amount không đổi |
| T16 | U-A sau sửa | Hai hàng/net0; khác tập rỗng, không có count/khóa B |
| T17 | U-B trước sửa | Đích không có dòng B trong cùng scope đã đọc thành công; thiếu hai khóa |
| T18 | U-0 truy cập | Từ chối theo contract; không lộ total hoặc count trái phép |
| T19 | Query/monitor không trả được metric | NOT_OBSERVED/BLOCKED với lý do, không thay bằng0 |
| T20 | Nguồn và đích khác snapshot | HOLD phép đối chiếu; căn cùng biên rồi tính lại |

## Lỗi thường gặp và cách sửa

| Sai lầm | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi `COUNT(DocumentNo)` là số dòng | Null bị bỏ qua; cột chứng từ không đồng nghĩa hạt dòng | Dùng count vật lý riêng; kiểm null/khóa và định nghĩa số chứng từ riêng |
| Đếm distinct số chứng từ không kèm công ty/năm/hệ | Các chứng từ khác nhau bị gộp | Dùng tổ hợp khóa đã được xác minh ở nguồn |
| Dùng net tiền để thay count | K1/K2 mất cùng lúc không đổi net | So count, tập khóa và tổng dương/âm |
| Chỉ so grand total count | Thiếu nhóm này có thể bù thừa nhóm khác | So ma trận nhóm và multiplicity theo khóa |
| Chỉ kiểm count nhóm, bỏ field | E5 đổi amount vẫn giữ mọi count | So từng field quan trọng theo đầy đủ khóa |
| Inner join bảng tổng nguồn–đích | Nhóm thiếu hoàn toàn bị loại khỏi bảng chênh | Tạo hợp khóa nhóm hoặc khung kỳ vọng có kiểm soát |
| Xóa null SourceType khỏi bảng | Mất bằng chứng chưa phân loại | Giữ nhóm chất lượng và chặn ký chiều loại bắt buộc |
| Suy loại chứng từ từ amount âm | Dấu tiền khác loại nguồn và thao tác delta | Giữ trường loại có nguồn gốc; mapping lớp kiểm soát có tên riêng |
| Suy mọi kỳ bằng tháng ngày | Sai lịch tài chính hoặc nhầm kỳ nạp | Chốt vai trò ngày/lịch; giữ fiscal key và reporting key riêng |
| Đếm sau join text mà không kiểm trước | Một dòng nhân theo ngôn ngữ/hiệu lực | Chốt cardinality, ngôn ngữ và count trước/sau join |
| Cộng distinct subtotal thành total | Một danh tính có thể nằm nhiều nhóm | Tính distinct ở scope total cần kiểm, không cộng máy móc |
| Dùng trạng thái job thay bằng chứng nghiệp vụ | Job có thể đã bỏ dòng theo filter hoặc report còn cũ | Nối run/filter/version với hiện trạng và report cùng biên |
| Ghi số0 khi metric/query lỗi | Không biết bị diễn thành không có dữ liệu | Giữ trạng thái quan sát và nguyên nhân, chạy lại khi đủ điều kiện |
| Dùng admin làm oracle quyền từng người | Mẫu số kỳ vọng rộng hơn quyền người dùng | Lập oracle U-A/U-B riêng và thử trên đường tiêu thụ thật |

## Bài thực hành

Các bài độc lập, dùng DT-06 ở mục3, đơn vị triệu VND. Giữ bốn khóa gốc và phạm vi kỳ06/2026, sổ0L, mốc18:00, trừ khi bài nói khác. Phần đáp án đặt riêng để người học tự tính trước.

### Bài 1 — Từ total đúng xuống nhóm thiếu

Đích trước sửa chỉ có K1. Hãy lập bảng count theo A/B và ControlClass; tính delta count và tiền đích trừ nguồn. Chỉ ra ba khóa thiếu và lý do không thể ký từ net120.

### Bài 2 — Hai lỗi khác nhau cùng net120

Ca X mất K1/K2; ca Y lặp K1/K2 thêm một lần trên tập đúng. Tính số dòng vật lý, số khóa khác nhau, tổng dương/âm và net của từng ca. Với ca Y, count chứng từ duy nhất có bắt lỗi không? Viết một tiêu chí Given–When–Then đủ phân biệt.

### Bài 3 — Tổng dòng đúng vẫn sai

Ca Z thay K4 bằng một bản sao K3. Một ca khác W giữ đủ bốn khóa nhưng K3=45/K4=75. Tính count vật lý/khóa và net Z. Nêu phép kiểm nào bắt W khi mọi count nhóm công ty/kỳ/lớp đều khớp.

### Bài 4 — Chưa có mã loại SAP

Cả bốn dòng SourceType đều null; ControlClass học tập vẫn có ba ORIGINAL và một REVERSAL. Hãy phân biệt kết quả `COUNT(*)`, `COUNT(SourceType)`, count theo ControlClass và quyết định nghiệm thu `AccountingDocumentType`. Đề xuất dữ kiện cần bổ sung mà không tự gán một mã loại.

### Bài 5 — Phân kỳ và nhóm bị biến mất

Một bản đích gắn riêng K4 sang ReportingPeriod2026-07. Một truy vấn so count khác chỉ inner join các nhóm nguồn/đích và không hiển thị B khi đích trước sửa không có B. Tính count/net của tháng06 và07 ở bản sai kỳ; giải thích cách xây bảng chênh không bỏ nhóm thiếu. Nêu lý do chưa được suy FiscalPeriod006 từ tình huống này.

### Bài 6 — Replay, quyền và hồ sơ kết luận

Sau nạp bù đúng, U-A thấy hai dòng/net0, U-B hai dòng/net120. Một lần replay tạo thêm K1/K2 nên U-AB có sáu hàng/net120. Hãy đưa quyết định cho count/replay, nêu kỳ vọng đúng khi export từng danh tính và viết kết luận ngắn phân biệt PASS fixture với phần runtime chưa thử. Không dùng U-AB ký thay U-A/U-B.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** A/ORIGINAL1→1, delta0; A/REVERSAL1→0, delta-1; B/ORIGINAL2→0, delta-2; B/REVERSAL0→0. Theo công ty A2→1, delta count-1, tiền0→120/delta+120; B2→0, delta count-2, tiền120→0/delta-120. Tổng4→1, count-3 nhưng delta tiền0. Thiếu S1/A/2026/61002/10, S1/B/2026/62001/10 và S1/B/2026/62002/10. L2 loại âm và L3 bị bỏ qua cần bằng chứng riêng; net120 chưa chứng minh đủ.

**Bài 2.** X: hai hàng/hai khóa, dương120, âm0, net120. Y: sáu hàng/bốn khóa, dương360, âm-240, net120. Trong Y, bốn khóa chứng từ duy nhất vẫn còn nên distinct chứng từ không bắt duplication. GWT: Given oracle bốn khóa và mỗi khóa một hàng hiện trạng; When thu nhận hoặc replay cùng phạm vi; Then physical=distinct=4, multiplicity từng khóa=1, dương240/âm-120, A0/B120 và amount từng khóa đúng; X hoặc Y phải FAIL dù net120.

**Bài 3.** Z có bốn hàng/ba khóa, dương270, âm-120, net150; thiếu K4 và K3 có hai bản. W bốn hàng/bốn khóa, dương240/âm-120/net120, số nhóm không đổi; so field theo khóa cho K3 delta45-75=-30, K4 delta75-45=+30. Sửa mapping/phân bổ ở tầng gây lỗi và retest cùng biên, không lấy tổng delta0 làm PASS.

**Bài 4.** COUNT(*)=4; COUNT(SourceType)=0 do null; ControlClass ORIGINAL3/REVERSAL1 theo mapping học tập. Không có nghĩa nguồn có0 dòng hoặc mã loại SAP chỉ có hai nhãn này. Chưa ký chiều AccountingDocumentType. Cần object.field đúng ngữ nghĩa/được phép dùng, metadata/kiểu dữ liệu, mapping theo khóa, phiên và oracle mã loại do người có thẩm quyền xác nhận; sau bổ sung chạy lại count/khóa và so nhóm. Không gán DR/SA bằng suy đoán.

**Bài 5.** Tháng06 K1/K2/K3: ba hàng, net75; tháng07 K4: một hàng, net45. Toàn bảng vẫn bốn hàng/net120. Bảng chênh dùng hợp nhóm nguồn/đích hoặc khung kỳ vọng đã duyệt, giữ nhóm chỉ có một phía; zero chỉ điền sau khi hai bên được đọc thành công và hợp lệ. Kỳ đề là kỳ báo cáo theo ngày hạch toán, không có fiscal variant/trường kỳ nguồn để chứng nhận006 trên SAP thật.

**Bài 6.** FAIL replay: U-AB sáu hàng/bốn khóa, dương360/âm-240, net120; K1/K2 nhân đôi. Đúng sau sửa vẫn bốn hàng một bản mỗi khóa; U-A chỉ K1/K2 hai hàng/net0, U-B chỉ K3/K4 hai hàng/net120, U-AB bốn hàng/net120, U-0 không được dữ liệu/tổng/count ngoài quyền. Kết luận mẫu: “ROWCOUNT-DT06-V1 đã tính oracle và thiết kế bộ thử count/khóa/công ty/kỳ báo cáo/ControlClass; kết quả replay nêu trên FAIL, cần sửa và retest. Quyền/query/source type thực, fiscal key và hiệu năng SAP runtime chưa thử thì NOT_TESTED. Chưa ký công bố production từ một total120.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai bảng có cùng số dòng không đồng nghĩa cùng tập dữ liệu?
2. Khi nào count chứng từ bằng count dòng và vì sao không được mặc định điều đó?
3. Nhóm bị thiếu hoàn toàn có thể biến mất khỏi truy vấn đối chiếu như thế nào?
4. Vì sao `COUNT(SourceType)=0` trong fixture không nói rằng không có giao dịch?
5. ControlClass REVERSAL khác mã loại SAP và thao tác xóa ở điểm nào?
6. Số0 của U-A sau sửa khác tình trạng chưa có dòng của U-B trước sửa ra sao?
7. Monitor báo thành công/count có thể thay cả kiểm chứng khóa và quyền không?
8. Vì sao so đúng snapshot và định nghĩa kỳ quan trọng trước khi phân loại chênh count?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Có thể mất một khóa và lặp khóa khác hoặc thay đổi field; cần distinct, multiplicity, tập khóa và so field.
2. Trong fixture mỗi chứng từ chỉ có một dòng doanh thu; chứng từ nhiều dòng sẽ làm hai đại lượng khác nhau. Phải giữ hạt/khóa riêng.
3. Inner join các bảng nhóm loại bỏ khóa nhóm chỉ có ở một phía. Dùng hợp nhóm hoặc khung kỳ vọng, cùng kiểm trạng thái đọc và chiều null.
4. Biểu thức đếm bỏ null; COUNT(*) vẫn4. Đây là thiếu dữ kiện loại nguồn, không phải tập rỗng.
5. REVERSAL là phân loại tham chiếu học tập; mã loại cần lấy từ nguồn cấu hình đã xác minh. Dòng đảo K2 là một khoản doanh thu âm có khóa riêng, không phải chỉ thị xóa K1.
6. U-A có hai dòng120/-120 bù nhau. U-B trước sửa không có hai khóa75/45 ở đích dù phải có theo oracle18:00; lỗi completeness khác kết quả net0 hợp lệ.
7. Không. Metric có đối tượng/hạt/giới hạn riêng, không chứng nhận đủ nhóm nghiệp vụ, đúng field hoặc đúng danh tính đọc ở mọi đường tiêu thụ.
8. Nguồn mới hơn hoặc kỳ theo lịch khác có thể trả một tập hợp lệ khác. Phải căn cùng biên/vai trò ngày/lịch và quyền trước khi kết luận thiếu hay thừa.

</details>

## Checklist nghiệm thu count theo nhóm

- [ ] Đã ghi rõ đang đếm dòng doanh thu, chứng từ, bản tin hay dòng kết quả tổng hợp.
- [ ] Nguồn và đích có cùng hạt hoặc có quy tắc chuyển hạt được kiểm chứng.
- [ ] Khóa dòng và khóa chứng từ giữ đầy đủ chiều cần thiết, không ép số làm mất mã.
- [ ] Có count hàng vật lý, khóa khác nhau, khóa rỗng và multiplicity.
- [ ] Công ty đi cùng định danh nguồn/client/ledger khi hạt yêu cầu.
- [ ] Kỳ báo cáo, kỳ tài chính và khoảng lượt nạp được tách tên/ngữ nghĩa.
- [ ] Loại nguồn có mapping có thẩm quyền; không suy mã loại từ dấu amount.
- [ ] Nhóm UNKNOWN và lỗi đọc được giữ riêng, không loại khỏi báo cáo để ký.
- [ ] Ma trận so sánh giữ cả nhóm thiếu và nhóm ngoài dự kiến.
- [ ] Mỗi con số0 được phân biệt với NOT_OBSERVED, lỗi quyền hoặc query lỗi.
- [ ] Count nhóm được kiểm cùng tập khóa, tổng dương/âm và amount từng khóa.
- [ ] Đã thử mất cặp triệt tiêu, lặp cặp triệt tiêu và sai field bù nhau.
- [ ] Count trước/sau join được giải thích bằng cardinality và filter có phiên.
- [ ] Replay không làm tăng số hàng hiện trạng hoặc thay amount của bốn khóa chuẩn.
- [ ] Report/export/drill-down được thử theo oracle của chính danh tính sử dụng.
- [ ] Log lượt nạp, biên nguồn, phiên đích, quy tắc và quan sát/retest được nối được với nhau.
- [ ] Kết luận ghi phạm vi PASS fixture và phần thực tế còn NOT_TESTED, không giả bằng chứng SAP.

## Tài liệu tham khảo

Các tài liệu dùng để xác minh ngữ nghĩa SQL, metadata và khả năng sản phẩm. DT-06, các ca sai lệch, hợp đồng count, ControlClass và SQL fixture là thiết kế học tập; chúng không phải metadata hoặc log SAP đã quan sát. Chọn đúng edition/release khi áp dụng. Một số trang SAP Help cần đối chiếu phiên bản hoặc chỉ mục tài liệu chính thức nếu nội dung không hiển thị trực tiếp.

1. [SAP HANA SQL Reference, COUNT Function, 2.0 SPS08](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/28c3b573c4354f75a1931202e2271d7c.html?version=2.0.08): ngữ nghĩa count và giá trị null/distinct.
2. [SAP Learning — Aggregating Data](https://learning.sap.com/courses/sap-hana-sql-script-basics-and-advanced-for-sap-hana/aggregating-data): COUNT(*), COUNT(cột), GROUP BY nhiều cột và HAVING; dùng đúng phạm vi kết quả.
3. [SAP Help — Journal Entry Item Basic](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/50b1d45d70f24030a47e381dba83f009.html): phạm vi dữ liệu tài chính và câu hỏi theo năm/kỳ, cùng lưu ý supported capabilities.
4. [SAP Help — Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html): các thuộc tính khoản mục, loại chứng từ và thông tin tham chiếu đảo trong ngữ cảnh object được mô tả; không giả định mọi field bắt buộc hay khả năng extraction.
5. [SAP Help — Fiscal Year and Calendar Year, SAP S/4HANA 2023](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest): kỳ/năm tài chính phụ thuộc định nghĩa lịch, không đồng nhất máy móc với tháng/năm dương lịch.
6. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html), [bản nguồn tài liệu SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): run messages/metrics, phạm vi count và giới hạn khi lấy metrics.
7. [SAP Help — Access Control, ABAP Data Models](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept): hạn chế đọc CDS trên đường truy cập tương ứng; không dùng kết quả một danh tính ký thay danh tính khác.
8. [SAP Help — Accounting Document, I_AccountingDocumentStdVH](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/deb6481153924d84845189c6827f68a4.html): ví dụ object phục vụ value help và các thuộc tính khóa chứng từ; có trường cần không chứng minh phù hợp làm nguồn trích xuất.
