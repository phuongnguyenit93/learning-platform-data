# Kiểm tra sản xuất dở dang, chênh lệch giá thành và kết quả settlement

## 1. Mục tiêu và ranh giới kiểm tra

Khi khóa sổ một lệnh sản xuất, báo cáo có số dư bằng 0 chưa đủ để kết luận đúng. Số dư có thể bằng 0 vì chi phí bị chuyển nhầm đối tượng nhận, một chứng từ bị bỏ sót hoặc một khoản được ghi hai lần rồi bù trừ. Người làm SAP Functional phải nối được ba lớp bằng chứng: trạng thái sản xuất, dòng vật tư và dòng giá trị.

Sau bài này, bạn có thể:

- Tách lượng đang sản xuất, lượng đã hoàn tất nhưng chưa nhập kho, sản phẩm đạt và phế phẩm.
- Phân biệt giá trị dở dang theo giả định bài tập với WIP do SAP tính theo cấu hình.
- Đối chiếu chi phí thực tế trên lệnh với giá trị nhập kho tiêu chuẩn.
- Kiểm tra chênh lệch trước settlement, đối tượng nhận, chứng từ settlement và số dư sau xử lý.
- Phát hiện việc ghi trùng xác nhận làm lại, cộng lại WIP hoặc phân bổ chênh lệch vào giá vốn khi chưa có căn cứ.
- Lập hồ sơ bằng chứng để bộ phận kế toán giá thành và sản xuất xác nhận cùng một kết quả.

Tình huống sử dụng nhánh lắp ráp MO-06 tại nhà máy NM01, tháng 06/2026, giờ Việt Nam. Dữ liệu giả lập, đơn vị tiền là đồng, bỏ qua thuế. Các bước dưới đây là hướng dẫn kiểm thử trên bản sao hoặc hệ thống đào tạo được cho phép, không phải chỉ thị chạy khóa sổ trên hệ thống đang vận hành.

Không cộng chi phí của lệnh bảo trì PM-22 vào MO-06. Không đưa mẻ phối trộn, lệnh theo đơn bán hoặc lệnh đối chứng MO-07 vào phép đối chiếu này. Mỗi nhánh có đối tượng chi phí và giả định riêng.

## 2. Bốn đại lượng không được đánh đồng

| Đại lượng | Câu hỏi nó trả lời | Bằng chứng cần có |
|---|---|---|
| Dở dang về lượng | Còn bao nhiêu sản phẩm cần tiếp tục xử lý? | Xác nhận công đoạn, kết quả kiểm tra, lượng chờ làm lại |
| WIP về giá trị | Bao nhiêu giá trị được xác định là sản xuất dở dang theo phương pháp áp dụng? | Phạm vi tính, phương pháp định giá, kỳ, kết quả tính và chứng từ liên quan |
| Chênh lệch giá thành | Chi phí và giá trị đầu ra lệch bao nhiêu trên cùng cơ sở so sánh? | Chi phí thực tế, giá trị nhập, trạng thái lệnh, cơ sở giá chuẩn |
| Settlement | Khoản nào đã chuyển từ lệnh sang đối tượng nhận nào? | Quy tắc nhận, kỳ, chứng từ, số tiền, log và số dư sau xử lý |

Một bộ đã lắp ráp xong nhưng chưa nhập kho không còn dở dang theo nghĩa còn công việc lắp ráp. Tuy nhiên, chi phí của bộ đó có thể vẫn nằm trên lệnh cho đến khi có sự kiện ghi nhận phù hợp. Vì vậy, không lấy duy nhất số sản phẩm chưa hoàn tất để suy ra toàn bộ số dư kế toán.

Trong Product Cost by Order theo mô hình truyền thống, cách xác định WIP dựa trên chi phí thực tế và khoản ghi giảm liên quan, đồng thời chịu ảnh hưởng của trạng thái lệnh. SAP mô tả việc hủy WIP đã tính khi lệnh đạt trạng thái hoàn tất phù hợp như DLV hoặc TECO. Đây là nguyên tắc của mô hình được tài liệu nêu, không phải lý do để áp một công thức WIP duy nhất cho mọi triển khai. Xem [Work in Process in Product Cost by Order](https://help.sap.com/docs/SAP_ERP/4808e98a72a54bb48612befba5ead85b/ebfe8c53d7d8ec23e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

### Chốt phương pháp trước khi so số

Trong hồ sơ thử, ghi rõ:

1. Sản phẩm và phiên bản SAP đang dùng.
2. Lệnh thuộc cách tính theo kỳ hay cách ghi nhận theo sự kiện.
3. Ledger, loại tiền, kỳ và phạm vi tổ chức của báo cáo.
4. Giá nhập kho, cơ sở tính WIP và thiết lập settlement được duyệt.
5. Phạm vi số liệu: toàn bộ vòng đời lệnh hay phát sinh riêng kỳ.
6. Mốc dữ liệu đã khóa để tái hiện kết quả.

SAP S/4HANA có cách xử lý liên kết WIP và chênh lệch với sự kiện nghiệp vụ, đồng thời có phương án kích hoạt thủ công theo thiết lập hỗ trợ. Không chạy thêm một quy trình thủ công chỉ vì đang học sơ đồ khóa sổ cuối kỳ nếu lệnh đã được xử lý theo sự kiện. Xem [Compare Event-Based Settlement and Manual Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/1171ebffae444d9fa9072364aae1b070.html?locale=en-US&state=PRODUCTION&version=2608.500).

## 3. Dữ kiện đầu vào của MO-06

### 3.1. Lệnh và vật tư

MO-06 phát hành ngày 14/06 cho 100 bộ V6. Lệnh giữ BOM B1 theo phê duyệt EC-06 ký ngày 13/06. Mỗi bộ dùng một thân và hai vòng G1.

BOM B2 có hiệu lực từ 15/06 đối với lệnh mới, thay G1 bằng G2. Không hồi tố B2 lên MO-06 để giải thích sai lệch vật tư hoặc giá thành của bài này.

| Dữ kiện | Giá trị |
|---|---:|
| Số lượng kế hoạch | 100 bộ |
| Giá một thân | 50.000 đồng |
| Giá một vòng G1 | 5.000 đồng |
| Kho đầu kỳ của nhánh | 105 thân, 220 vòng G1 |
| Giá nhập kho tiêu chuẩn | 75.000 đồng/bộ |
| Giao dịch ngoài các mốc đã nêu | Không có |

### 3.2. Nhật ký nghiệp vụ

| Ngày | Nghiệp vụ |
|---|---|
| 14/06 | Cấp 100 thân và 200 vòng G1 lô G-14; phát sinh 1.000.000 nhân công và 500.000 chi phí chung. |
| 15/06 | Có 90 bộ đạt, 6 bộ chờ làm lại, 4 bộ loại. Cả 100 bộ đã qua công đoạn lắp ráp. Chưa nhập 95 bộ tốt ở mốc này. |
| 16/06 | Cấp riêng 6 vòng G1 lô G-16 để thay 6 vòng cũ; phát sinh 120.000 nhân công làm lại. |
| 17/06 | Tái kiểm: 5 bộ đạt, 1 bộ loại. Nhập kho toàn bộ 95 bộ tốt. Xuất 30 bộ thuộc nhóm đạt lần đầu cho KH-06 theo PX-06. |

CF-16 là xác nhận làm lại do MES ghi lúc 14:00 ngày 16/06, đến ERP lúc 14:20 và bị gửi lặp lúc 14:25. Kết quả nghiệp vụ chỉ có một lần làm lại 6 bộ, sử dụng 6 vòng thay và 120.000 công. Phiếu cấp 6 vòng đã được ghi riêng, không được xuất thêm 6 vòng khi tiếp nhận CF-16.

Sáu bộ sau làm lại vẫn chờ tái kiểm đến 17/06. Việc tiếp nhận CF-16 không tạo thêm 6 thành phẩm nhập kho.

### 3.3. Giả định WIP dùng riêng cho bài thử

Tại 15/06, chỉ 6 bộ chờ làm lại là dở dang theo lượng. Giá trị của phần này được bài thử định theo vật tư đã cấp:

```text
Vật tư một bộ = 50.000 + 2 × 5.000 = 60.000 đồng
WIP mẫu của 6 bộ = 6 × 60.000 = 360.000 đồng
```

Đây là giả định kiểm thử, không phải quy tắc WIP mặc định của SAP. Phải theo dõi riêng 90 bộ hoàn tất chờ nhập kho và 4 bộ đã loại tại cùng thời điểm. Không gọi toàn bộ 96 bộ chưa nhập kho là 96 bộ đang cần sản xuất tiếp.

## 4. Chuẩn bị bộ bằng chứng trước khóa sổ

Dùng một mã lần kiểm tra để liên kết các bản trích xuất. Không chỉ chụp một màn hình tổng hợp; cần truy ngược được mỗi con số về chứng từ hoặc dòng báo cáo.

| Nhóm bằng chứng | Nội dung cần giữ |
|---|---|
| Lệnh MO-06 | Mã lệnh, sản phẩm, nhà máy, lượng kế hoạch, trạng thái, mốc cập nhật, phiên bản BOM áp dụng |
| Vật tư cấp phát | Chứng từ gốc, tham chiếu lệnh, vật tư, lô, lượng, đơn vị, ngày hạch toán, giá trị và đảo chứng từ nếu có |
| Xác nhận sản xuất | Yield, lượng loại, lượng làm lại, thời điểm sự kiện, thời điểm đến ERP, tham chiếu chống lặp |
| Chi phí chuyển đổi | Chứng từ công, hoạt động nội bộ, chi phí chung và cơ sở tính tương ứng |
| Nhập thành phẩm | Lượng 95 bộ, ngày nhập, giá tiêu chuẩn, giá trị ghi nhận, tham chiếu lệnh |
| Xuất theo PX-06 | Lượng 30 bộ, nguồn nhóm đạt lần đầu, giá trị tồn giảm và giá vốn theo giả định |
| WIP | Mốc 15/06 và mốc kết thúc; phạm vi, phương pháp và trạng thái xử lý |
| Settlement | Quy tắc nhận đã duyệt, kỳ, lần xử lý, log, chứng từ nguồn/nhận và số dư trước/sau |

Nếu đang dùng dữ liệu đã xuất ra bảng, giữ nguyên cả đơn vị tiền và dấu số tiền gốc. Một báo cáo hiển thị số ghi Có âm, báo cáo khác tách cột Nợ/Có; phải quy về cùng quy ước trước khi cộng.

Trong bảng đối chiếu của bài, chi phí ghi vào lệnh được trình bày dương, giá trị nhập và settlement ghi giảm được trừ. Đây là quy ước trình bày, không đổi dấu chứng từ trong hệ thống.

## 5. Kiểm tra lượng trước khi giải thích giá trị

### 5.1. Bảo toàn sản lượng

Tại 15/06:

```text
100 bộ đã lắp ráp = 90 đạt + 6 chờ làm lại + 4 loại
```

Tại 17/06:

```text
6 bộ làm lại = 5 đạt + 1 loại
100 bộ ban đầu = 95 bộ tốt + 5 bộ phế
Dở dang còn phải xử lý = 0
95 bộ nhập kho = 30 bộ xuất theo PX-06 + 65 bộ còn kho
```

Không cộng 6 bộ làm lại vào sản lượng gốc để thành 106 bộ. Làm lại mô tả một lần xử lý bổ sung trên sản phẩm đã có, không phải sản xuất thêm 6 bộ mới.

Không buộc số lượng nhập thành phẩm thành 100 chỉ để đóng lệnh. Chênh lệch giữa 100 kế hoạch và 95 sản phẩm đạt được giải thích bằng 5 phế phẩm và hồ sơ xử lý phù hợp.

### 5.2. Bảo toàn vật tư

| Vật tư | Đầu kỳ | Xuất cho MO-06 | Cuối nhánh |
|---|---:|---:|---:|
| Thân | 105 | 100 | 5 |
| Vòng G1 | 220 | 200 + 6 = 206 | 14 |

Đối chiếu sâu hơn với vòng G1:

```text
206 vòng đã xuất = 190 trên 95 sản phẩm đạt
                 + 10 trên 5 sản phẩm phế
                 + 6 vòng cũ tháo bỏ khi làm lại
```

Sáu vòng mới dùng để thay đã nằm trong 190 vòng trên sản phẩm đạt và 10 vòng trên sản phẩm phế. Không cộng chúng thêm lần nữa vào phía sử dụng khi đã dùng phân rã trên.

Sai lượng thường dẫn đến sai giá trị. Nếu ERP ghi thêm một phiếu xuất 6 vòng vì nhận CF-16, chi phí vật tư và tồn G1 cùng lệch; không chữa bằng một khoản settlement bù chênh lệch.

## 6. Đối chiếu WIP tại mốc 15/06

### 6.1. Lập bảng phân loại vật lý

| Nhóm tại 15/06 | Số bộ | Tình trạng | Cách dùng trong bài |
|---|---:|---|---|
| Đạt lần đầu | 90 | Hoàn tất, chờ nhập kho | Theo dõi riêng, không gọi là 90 bộ chờ làm lại |
| Chờ làm lại | 6 | Còn cần xử lý và tái kiểm | Dùng cho WIP mẫu 360.000 |
| Đã loại | 4 | Không phải sản phẩm đạt | Theo dõi phế, không để lại như lượng còn phải hoàn thành |
| Tổng | 100 | Đã qua lắp ráp | Đối chiếu với xác nhận ban đầu |

Phiếu kiểm thử phải ghi rõ: “360.000 đồng chỉ là giá trị mẫu của 6 bộ dở dang theo giả định vật tư”. Không viết “WIP kế toán của toàn bộ MO-06 chắc chắn là 360.000”.

Ở mốc này, chi phí đã nêu cho 14/06 là 7.500.000 đồng và chưa có nghiệp vụ nhập thành phẩm của 17/06. Vì vậy, toàn bộ số dư chi phí chưa được ghi giảm trên lệnh không thể bị bỏ qua chỉ vì worksheet đang theo dõi 6 bộ. Muốn so với WIP do SAP tính, phải đối chiếu đầy đủ chính sách định giá, trạng thái và các bút toán ở cùng mốc.

### 6.2. Ba câu hỏi khi báo cáo không bằng 360.000

1. Báo cáo đang phản ánh toàn lệnh hay riêng nhóm 6 bộ?
2. Báo cáo đang tính theo chi phí thực tế, mục tiêu hay giả định vật tư của bài?
3. Hệ thống đã ghi nhận đủ nhập kho và thay đổi trạng thái đến thời điểm nào?

Nếu hai bên khác phạm vi hoặc khác phương pháp, đó chưa phải lỗi tính toán. Ghi thành chênh lệch cơ sở so sánh trước khi yêu cầu sửa hệ thống.

### 6.3. Khi kết thúc sản xuất

Tại 17/06, 95 bộ đạt đã nhập kho, 5 bộ phế đã xác định, không còn bộ cần sản xuất tiếp. WIP mẫu về lượng và giá trị của nhánh bằng 0.

Trong hệ thống SAP cụ thể, kiểm tra tiếp kết quả xử lý WIP và chứng từ liên quan. Không đánh dấu WIP kế toán bằng 0 chỉ từ bảng lượng, cũng không đặt DLV hoặc TECO đơn thuần để ép báo cáo hết số dư. Trạng thái phải phản ánh việc thực tế và được cập nhật đúng quy trình đã duyệt.

## 7. Đối chiếu chi phí thực tế trên lệnh

Chốt chi phí đến khi đã ghi đủ phần làm lại:

| Khoản chi phí | Phép tính | Giá trị đồng |
|---|---|---:|
| Thân | 100 × 50.000 | 5.000.000 |
| Vòng G1 cấp ban đầu | 200 × 5.000 | 1.000.000 |
| Vòng G1 làm lại | 6 × 5.000 | 30.000 |
| Nhân công ban đầu | Theo dữ kiện | 1.000.000 |
| Chi phí chung | Theo dữ kiện | 500.000 |
| Nhân công làm lại | Theo dữ kiện | 120.000 |
| **Tổng chi phí thực tế** | | **7.650.000** |

Có thể gộp hai dòng vòng G1 thành 1.030.000 đồng để so với sổ tổng hợp, nhưng trong bảng truy chứng từ nên giữ riêng 200 vòng và 6 vòng. Tách dòng giúp tìm lỗi lặp CF-16.

### Đối chiếu tính duy nhất của CF-16

| Mốc | Ý nghĩa | Kỳ vọng |
|---|---|---|
| 16/06, 14:00 | MES ghi nhận sự kiện | Một nghiệp vụ làm lại 6 bộ |
| 16/06, 14:20 | ERP nhận lần đầu | Liên kết đến nghiệp vụ hợp lệ |
| 16/06, 14:25 | ERP nhận lại cùng tham chiếu | Không tạo thêm lượng hoặc chi phí |

Khóa nhận diện lặp phải được kiểm tra theo cơ chế tích hợp đã thiết kế. Bài này không tự đặt một cấu hình giao diện mới. Bằng chứng tối thiểu là hai lần nhận đều truy về cùng nghiệp vụ gốc, không xuất thêm vòng, không ghi thêm 120.000 công và không nhập thêm thành phẩm.

Nếu một lần xử lý thực sự bị đảo và ghi lại, đối chiếu chuỗi chứng từ gốc–đảo–ghi lại. Đừng chỉ đếm số dòng, vì nhiều dòng kỹ thuật có thể đại diện cho một giá trị nghiệp vụ ròng.

## 8. Tính giá trị nhập và chênh lệch trước settlement

### 8.1. Giá trị ghi giảm do nhập kho

```text
95 bộ đạt × 75.000 đồng/bộ = 7.125.000 đồng
```

Đây là giá trị nhập theo giá tiêu chuẩn đã cho, không phải lấy toàn bộ chi phí thực tế chia đều rồi thay giá nhập.

### 8.2. Số dư trước chuyển chênh lệch

Theo các nghiệp vụ của nhánh, tại mốc hoàn tất và trước settlement:

```text
Chi phí thực tế ghi vào lệnh           7.650.000
Trừ giá trị nhập kho tiêu chuẩn       (7.125.000)
Chênh lệch bất lợi còn trên lệnh         525.000
```

Kết quả 525.000 là chênh lệch tổng theo phép đối chiếu của bài. Nó không chứng minh rằng toàn bộ khoản này là “chênh lệch giá mua”. Giá vật tư trong dữ kiện không thay đổi; lượng đầu ra đạt thấp hơn kế hoạch và có chi phí làm lại.

Một cầu nối phân tích giản lược:

```text
Chi phí ban đầu                    = 7.500.000 = 100 × 75.000
Giảm giá trị đầu ra do 5 bộ phế     =   375.000 =   5 × 75.000
Chi phí thêm cho làm lại           =   150.000 = 30.000 + 120.000
Tổng cầu nối                       =   525.000
```

Đây là cách giải thích số học của bộ dữ liệu, không phải kết quả tự động phân loại variance category trong SAP. Muốn khẳng định loại chênh lệch SAP, phải xem cơ sở mục tiêu, thiết lập phân tách và dòng kết quả thực tế.

Trong quy trình tính chênh lệch truyền thống được SAP mô tả, trạng thái lệnh và phiên bản chi phí mục tiêu có vai trò trong điều kiện và kết quả tính. Không suy một mã trạng thái đủ cho mọi quy trình, hoặc gán thủ công tất cả chênh lệch vào một loại để khớp tổng. Xem [Variance Calculation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/c2de385313e57d77e10000000a441470.html).

## 9. Kiểm tra settlement: đúng nguồn, đúng nhận, đúng kỳ

### 9.1. Điều kiện trước xử lý

Trước khi xác nhận kết quả settlement, cần có đủ các điều kiện nghiệp vụ:

- MO-06 phản ánh đúng 95 bộ đạt, 5 phế và không còn dở dang.
- Toàn bộ chi phí đã nêu được ghi một lần, đúng MO-06.
- Nhập kho đạt 95 bộ, giá trị 7.125.000.
- Chênh lệch trước chuyển là 525.000 theo cùng phạm vi.
- Quy tắc và đối tượng nhận chênh lệch đã được phê duyệt.
- Kỳ, loại tiền, ledger, quyền thao tác và cách chạy phù hợp hệ thống thử.
- Không có lần xử lý khác đang thay đổi cùng lệnh trong lúc chụp số liệu đối chiếu.

Dữ kiện chỉ yêu cầu chuyển đủ 525.000 sang “đối tượng nhận chênh lệch đã duyệt”; không cung cấp mã tài khoản hoặc mã đối tượng cụ thể. Trong bài thực hành, ghi lại mã thực từ cấu hình đã được người phụ trách cung cấp, không tự đặt.

CC-01 thuộc nhánh quyết toán bảo trì PM-22 trong bộ dữ liệu chung. Không lấy CC-01 làm đối tượng nhận MO-06 chỉ vì đó là mã cost center đã xuất hiện ở tình huống khác.

### 9.2. Đối chiếu trước và sau

| Chỉ tiêu | Trước settlement | Sau settlement đạt yêu cầu |
|---|---:|---:|
| Chi phí thực tế gốc của MO-06 | 7.650.000 | Vẫn truy được 7.650.000 |
| Giá trị nhập thành phẩm | 7.125.000 | Vẫn truy được 7.125.000 |
| Chênh lệch được chuyển trong bài | 0 | 525.000 |
| Số dư MO-06 theo phép đối chiếu | 525.000 | 0 |
| WIP kết thúc của nhánh | 0 | 0 |

Công thức đối chiếu sau xử lý:

```text
7.650.000 − 7.125.000 − 525.000 = 0
```

“Chi phí gốc vẫn truy được” nghĩa là settlement không xóa lịch sử vật tư và công. Tùy báo cáo, số liệu gộp sau ghi giảm có thể hiển thị khác; phải giữ được cột phát sinh gốc, ghi giảm nhập kho và ghi giảm settlement để giải thích.

Ở phía nhận, tìm chứng từ liên kết đến nguồn MO-06 với giá trị phù hợp, đúng kỳ và đối tượng đã duyệt. Khi có ledger hoặc loại tiền song song, đối chiếu từng phạm vi tương ứng; không cộng các bản thể hiện của cùng nghiệp vụ thành chi phí mới.

### 9.3. Phân biệt hoàn tất theo sự kiện và chạy theo kỳ

Với mô hình theo sự kiện, lần giao hàng cuối và trạng thái phù hợp có thể làm phát sinh xử lý WIP/chênh lệch theo thiết kế. SAP Learning minh họa việc hoàn tất giao sản xuất làm xóa WIP và ghi chuyển chênh lệch để giải phóng số dư lệnh. Khi kiểm thử mô hình này, truy sự kiện và chứng từ đã sinh trước khi cân nhắc chạy lại. Xem [Analyzing the Settlement of a Finally Delivered Production Order](https://learning.sap.com/courses/detailing-production-accounting-by-order/analyzing-the-settlement-of-a-finally-delivered-production-order_e8549802-97b8-4d4d-aacc-27ba25f561ce).

Với mô hình xử lý theo kỳ hoặc chạy thủ công được cấu hình, ghi lại bộ tham số của lần thử, xem log và kết quả mô phỏng nếu chức năng hỗ trợ trước khi xử lý chính thức trong môi trường được phép.

Bài không ấn định một transaction code hay một Fiori app cho mọi phiên bản. Người học phải chọn ứng dụng được cấp trong hệ thống thử, đồng thời chứng minh các đầu vào và đầu ra ở trên.

### 9.4. Chạy lại không đồng nghĩa chuyển thêm cùng số tiền

Nếu không có phát sinh mới, việc kiểm tra lại không được làm tổng số chuyển từ MO-06 tăng từ 525.000 thành 1.050.000. Xác định lần xử lý tạo chứng từ, lần chỉ đọc kết quả, lần mô phỏng hoặc lần bị bỏ qua theo log.

Nếu có chi phí đến muộn, không ép số dư bằng 0 bằng cách bỏ dòng chi phí. Ghi nhận đúng quy trình, xác định ảnh hưởng kỳ, xử lý lại theo cơ chế hệ thống được duyệt và giữ đầy đủ dấu vết điều chỉnh. Tình huống gốc không có phát sinh đến muộn ngoài các dữ kiện đã nêu.

## 10. Đối chiếu tồn kho và giá vốn mà không phân bổ sớm

Sau khi nhập 95 bộ và xuất 30 bộ theo PX-06:

| Khoản mục | Phép tính | Giá trị đồng |
|---|---|---:|
| Thành phẩm còn kho | 65 × 75.000 | 4.875.000 |
| Giá vốn mẫu của hàng đã xuất | 30 × 75.000 | 2.250.000 |
| Tổng giá trị đầu ra theo giá nhập | 95 × 75.000 | 7.125.000 |

```text
4.875.000 + 2.250.000 = 7.125.000
7.125.000 + 525.000 = 7.650.000
```

Hai phép tính trả lời hai câu hỏi khác nhau. Phép đầu đối chiếu tồn và giá vốn với giá nhập. Phép sau nối tổng đầu ra tiêu chuẩn với chi phí thực tế và chênh lệch đã chuyển.

Theo giả định, chưa phân bổ chênh lệch vào giá vốn. Vì vậy:

- Không cộng toàn bộ 525.000 vào 2.250.000 để công bố giá vốn mới.
- Không chia 525.000 theo tỷ lệ 30/95 và 65/95 rồi ghi đó là kết quả SAP.
- Không đổi đơn giá 75.000 thành 7.650.000/95 để sửa ngược giá nhập.
- Không coi số dư MO-06 bằng 0 là bằng chứng tồn kho đã được định giá lại.

Nếu triển khai có một quy trình định giá tiếp theo, đó là bước kiểm tra riêng với chính sách, kỳ và chứng từ của bước đó. Không đưa một kết quả chưa chạy vào hồ sơ settlement hiện tại.

## 11. Bài thực hành độc lập

### 11.1. Đề bài

Bạn nhận bộ dữ liệu MO-06 tại NM01 nêu ở phần 3. Người phụ trách yêu cầu một bảng kiểm tra cho hai mốc 15/06 và 17/06, cùng kết quả sau settlement thử.

Không dùng sẵn các kết quả ở phần tự đối chiếu dưới đây để điền bảng. Hãy tính từ lượng, đơn giá và nghiệp vụ.

Nhiệm vụ:

1. Phân loại 100 bộ tại 15/06 thành ba nhóm, xác định lượng thực sự còn cần làm lại.
2. Tính WIP mẫu theo vật tư của nhóm đó; viết một câu giải thích tại sao chưa thể dùng số này thay toàn bộ WIP kế toán SAP.
3. Đối chiếu lượng thân và vòng G1 cuối nhánh.
4. Tính tổng chi phí thực tế, giá trị nhập kho và chênh lệch trước settlement.
5. Mô tả bằng chứng cho thấy CF-16 không gây ghi trùng vật tư, công hoặc sản lượng.
6. Chỉ ra thông tin còn phải lấy từ cấu hình được duyệt trước khi xác nhận đúng đối tượng nhận settlement.
7. Lập bảng nguồn–nhận–số tiền–kỳ và chứng minh số dư MO-06 sau chuyển.
8. Tính giá trị 65 bộ còn kho và giá vốn 30 bộ xuất; nêu khoản chưa được phân bổ vào giá vốn.
9. Thiết kế ít nhất ba phép thử âm và chỉ rõ chỉ tiêu nào sẽ sai.
10. Kết luận đạt hoặc chưa đạt dựa trên bằng chứng, không chỉ trên thông báo xử lý thành công.

### 11.2. Mẫu bảng người học điền

| Mã kiểm tra | Phạm vi | Giá trị tính độc lập | Giá trị đọc được | Chứng từ/tham chiếu | Chênh lệch | Kết luận |
|---|---|---:|---:|---|---:|---|
| WIP-15 | 6 bộ chờ làm lại, giả định vật tư | | | | | |
| QTY-17 | Tốt, phế, dở dang và nhập kho | | | | | |
| MAT-17 | Thân và vòng G1 | | | | | |
| COST-17 | Chi phí thực tế MO-06 | | | | | |
| GR-17 | Thành phẩm nhập giá tiêu chuẩn | | | | | |
| VAR-17 | Chênh lệch trước chuyển | | | | | |
| SET-06 | Chuyển đến đối tượng đã duyệt | | | | | |
| BAL-06 | Số dư sau chuyển | | | | | |
| INV-17 | Tồn thành phẩm và giá vốn PX-06 | | | | | |

Dòng WIP-15 phải ghi rõ giới hạn mô hình. Nếu giá trị đọc được lấy từ một báo cáo SAP toàn lệnh, bổ sung dòng riêng cho báo cáo đó thay vì đặt hai phạm vi khác nhau vào cùng một dòng so sánh.

## 12. Tự đối chiếu sau khi làm

### 12.1. Các kết quả số học bắt buộc

| Chỉ tiêu | Kết quả của tình huống |
|---|---:|
| Nhóm 15/06 | 90 đạt chờ nhập, 6 chờ làm lại, 4 loại |
| WIP mẫu 15/06 | 360.000 đồng, chỉ cho 6 bộ theo vật tư |
| Thành phẩm tốt cuối nhánh | 95 bộ |
| Phế phẩm cuối nhánh | 5 bộ |
| Dở dang cuối nhánh | 0 bộ |
| Tồn vật tư | 5 thân, 14 vòng G1 |
| Chi phí thực tế MO-06 | 7.650.000 đồng |
| Giá trị nhập kho tiêu chuẩn | 7.125.000 đồng |
| Chênh lệch bất lợi trước settlement | 525.000 đồng |
| Chuyển đến đối tượng nhận đã duyệt | 525.000 đồng |
| Số dư MO-06 sau chuyển | 0 đồng |
| Tồn 65 thành phẩm theo giá chuẩn | 4.875.000 đồng |
| Giá vốn 30 bộ theo giá nhập | 2.250.000 đồng |

Một câu trả lời đạt phải nêu được cả phần chưa được cung cấp: mã đối tượng nhận cụ thể, tài khoản và cách thể hiện chứng từ theo hệ thống thử. Không tự điền mã giả rồi trình bày như cấu hình đã xác nhận.

### 12.2. Những dấu hiệu sai và cách khoanh vùng

| Dấu hiệu | Điểm cần kiểm tra trước | Không được chữa bằng |
|---|---|---|
| WIP mẫu bị cộng vào tổng chi phí thành 8.010.000 | 360.000 là phần giá trị của vật tư đã có trong lệnh | Ghi thêm một bút toán chi phí 360.000 |
| Chi phí vòng tăng thêm 30.000 | Phiếu cấp riêng 6 vòng và xử lý CF-16 có ghi trùng không | Giảm settlement bằng tay để khớp |
| Công tăng thêm 120.000 | Bản tin lặp 14:25 có tạo thêm xác nhận không | Bỏ một dòng báo cáo mà không xử lý chứng từ |
| Nhập thành phẩm vượt 95 bộ | CF-16 có bị hiểu là sản lượng mới hoặc 6 bộ chưa tái kiểm đã nhập không | Tăng phế hoặc sửa giá nhập để bù |
| Số dư trước chuyển không bằng 525.000 | Thiếu công làm lại, sai giá trị nhập, sai phạm vi kỳ hoặc phát sinh ngoài nhánh | Kết luận hệ thống tính sai ngay |
| Sau chuyển số dư bằng 0 nhưng nhận sai mã | Quy tắc nhận, chứng từ phía nhận và phê duyệt | Chấp nhận vì nguồn đã hết số dư |
| Tồn hoặc giá vốn tự tăng sau worksheet | Có giả lập phân bổ chênh lệch chưa được cho phép không | Gọi worksheet là kết quả hạch toán SAP |

### 12.3. Bộ phép thử âm gợi ý

Thực hiện từng phép thử trên bản sao độc lập, khôi phục dữ liệu gốc trước phép tiếp theo. Không cộng các sai số của nhiều phép thử rồi so với đáp án chuẩn.

| Mã | Biến đổi thử | Kỳ vọng phát hiện |
|---|---|---|
| N1 | Cố tính 90 bộ đạt chờ nhập là 90 bộ chờ làm lại | Bảng phân loại không khớp hồ sơ kiểm tra 15/06; WIP mẫu bị sai phạm vi |
| N2 | Gửi lại CF-16 với cùng tham chiếu | Không tăng lượng, vật tư hoặc công; nếu tăng phải báo lỗi chống lặp |
| N3 | Bỏ riêng 120.000 công làm lại khỏi bản trích xuất | Tổng chi phí bảng giảm còn 7.530.000, chênh lệch tính ra 405.000; truy lại chứng từ công bị thiếu |
| N4 | Ghi thêm một phiếu cấp 6 vòng ngoài phiếu hợp lệ | Chi phí tăng 30.000, tồn G1 giảm từ 14 xuống 8 nếu không đảo; đối chiếu vật tư thất bại |
| N5 | Chỉ chuyển 500.000 thay vì 525.000 | Còn số dư 25.000 trên nguồn, chưa đạt tiêu chí chuyển đủ của bài |
| N6 | Chuyển đủ 525.000 nhưng tới đối tượng không được duyệt | Nguồn có thể bằng 0 nhưng tiêu chí đúng nhận thất bại |
| N7 | Tự phân bổ 525.000 vào tồn và giá vốn trong worksheet | Vi phạm giả định chưa phân bổ; không chấp nhận như kết quả hiện tại |
| N8 | Đọc báo cáo sau settlement rồi trừ thêm 525.000 lần nữa | Phát hiện dùng số dư ròng làm số gốc và ghi giảm hai lần trong bảng |

Ở N3 và N4, các số là kết quả của biến đổi thử được nêu, không thay dữ kiện chuẩn. Đối với lỗi ghi thực vào hệ thống thử, mọi đảo và ghi lại phải theo quyền và quy trình được duyệt; không chỉnh trực tiếp bảng dữ liệu để làm mất dấu vết.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Chỉ kết luận đạt khi cả năm nhóm sau đều đạt:

**Lượng:** 100 bộ gốc được giải thích thành 95 tốt và 5 phế; không còn dở dang; nhập 95, xuất 30, tồn 65; thân và G1 khớp.

**Chi phí:** Truy được đủ 7.650.000 đến nghiệp vụ nguồn; CF-16 chỉ ghi một lần; không thêm WIP như chi phí mới; không trộn chi phí PM-22.

**WIP:** Mốc 15/06 có 360.000 theo mô hình vật tư của 6 bộ, ghi rõ phạm vi; mốc kết thúc không còn sản phẩm cần xử lý; kết quả WIP kế toán được kiểm tra riêng đúng phương pháp hệ thống.

**Settlement:** Đúng nguồn MO-06, kỳ và đối tượng được duyệt; chuyển đủ 525.000, số dư nguồn bằng 0, chứng từ phía nhận truy được; không có khoản chuyển lặp.

**Tồn và giá vốn:** 4.875.000 cộng 2.250.000 bằng 7.125.000; chưa tự phân bổ chênh lệch vào hai số này.

Mẫu kết luận:

> MO-06 tại NM01 đã được đối chiếu theo cùng phạm vi dữ liệu: chi phí gốc 7.650.000 đồng, nhập kho 7.125.000 đồng, chênh lệch 525.000 đồng. Hồ sơ settlement thử chứng minh chuyển đủ đến đối tượng được duyệt, số dư lệnh bằng 0. Tồn và giá vốn vẫn theo giá nhập tiêu chuẩn. Giá trị 360.000 tại 15/06 chỉ thuộc mô hình dở dang vật tư của 6 bộ, không được cộng lại vào tổng chi phí hoặc dùng thay mọi báo cáo WIP SAP.

Chỉ sử dụng mẫu kết luận khi đã có bằng chứng thật của lần thử. Nếu thiếu quy tắc nhận, log hoặc chứng từ nhận, ghi “chưa đủ bằng chứng nghiệm thu settlement”, kể cả khi các phép tính trên giấy đều đúng.

## 14. Tóm tắt cần nhớ

- Dở dang về lượng, WIP kế toán và số dư lệnh không phải cùng một chỉ tiêu.
- WIP 360.000 của bài là phần giá trị vật tư đã nằm trong chi phí, không phải chi phí cộng thêm.
- Chi phí thực tế 7.650.000, giá trị nhập 7.125.000 và chênh lệch 525.000 phải nối được bằng chứng từ.
- Settlement đúng phải giải thích cả nguồn, đối tượng nhận, kỳ, số tiền và số dư sau xử lý.
- Không chuyển chênh lệch sang giá vốn, tồn kho hoặc đối tượng khác ngoài giả định và phê duyệt đã có.
- Số dư bằng 0 là một điều kiện đối chiếu, không thay thế việc kiểm tra đầy đủ và tính duy nhất của nghiệp vụ.
