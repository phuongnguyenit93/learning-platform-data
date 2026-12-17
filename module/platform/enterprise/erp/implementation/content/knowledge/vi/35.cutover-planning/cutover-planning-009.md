# Điểm quyết định quay lui và trách nhiệm bảo toàn dữ liệu

## 1. Mục tiêu và bối cảnh

Cutover là giai đoạn chuyển hoạt động từ hệ thống nguồn sang hệ thống đích theo một kế hoạch có thời điểm, thứ tự và điều kiện kiểm soát. Đây là thời điểm dữ liệu, giao dịch, người dùng, tích hợp và trách nhiệm vận hành cùng thay đổi. Một đợt cutover không được coi là thành công chỉ vì dữ liệu đã được nạp hoặc màn hình đích đã mở được. Doanh nghiệp phải chứng minh dữ liệu đúng, số dư được đối chiếu, người dùng có quyền phù hợp, tích hợp hoạt động, có khả năng phục hồi và các bộ phận đã xác nhận.

**Rollback** là quyết định quay lại trạng thái vận hành đã được xác định trước khi cutover, khi điều kiện go-live không đạt hoặc rủi ro không thể chấp nhận. Quyết định này cần được đưa ra trước khi cửa sổ khôi phục đóng lại. Nếu chờ đến khi mọi cách sửa đều thất bại, thời gian phục hồi có thể không còn đủ để đưa doanh nghiệp trở lại trạng thái an toàn.

Bài học này tập trung vào **điểm quyết định quay lui và trách nhiệm bảo toàn dữ liệu**. Trọng tâm gồm: xác lập mốc chốt dữ liệu nguồn; bảo vệ bản sao và nhật ký; phát hiện lỗi mapping dù tổng số dư vẫn cân; phân biệt sửa lỗi với nạp chồng; tính ngược thời gian khôi phục; xác định người có quyền quyết định; và bàn giao dữ liệu, giao dịch ngoại tuyến sau khi hệ thống được mở lại.

Sau bài học, người học có thể:

- Phân biệt cutover, rollback, retry, reset và forward fix.
- Xác định rollback window từ thời hạn mở hệ thống và thời gian khôi phục đã kiểm chứng.
- Thiết lập snapshot, backup, freeze point và bằng chứng nguồn.
- Bảo toàn log từng lượt chạy, mapping version và dữ liệu sai để điều tra.
- Đối chiếu số dư theo đối tượng, đối tác, chứng từ, hạn thanh toán và tài khoản.
- Phát hiện sai mapping dù tổng phải thu và bảng cân đối thử vẫn cân.
- Chọn reset hoặc reversal được hỗ trợ trước khi chạy lại migration.
- Quyết định go/no-go theo dữ liệu, vận hành, quyền, kết nối và nhân sự.
- Xử lý giao dịch ngoại tuyến phát sinh trong cửa sổ chuyển đổi đúng một lần.
- Bàn giao quyết định dự án, nhật ký kỹ thuật và xác nhận nghiệp vụ riêng biệt.

## 2. Phân biệt cutover, rollback và các cách khắc phục

| Thuật ngữ | Ý nghĩa | Khi sử dụng |
| --- | --- | --- |
| Cutover | Chuyển từ hệ thống nguồn sang đích theo kế hoạch | Khi điều kiện chuyển đổi đã sẵn sàng |
| Rollback | Khôi phục trạng thái vận hành đã chọn trước cutover | Khi không đạt điều kiện go-live hoặc rủi ro vượt ngưỡng |
| Forward fix | Sửa lỗi ngay trên đường chuyển đổi hiện tại rồi tiếp tục | Chỉ khi còn đủ thời gian, dữ liệu được bảo toàn và chủ nghiệp vụ chấp nhận |
| Reset | Đưa môi trường thử về trạng thái sạch theo thủ tục được hỗ trợ | Trước khi chạy lại một lượt thử |
| Reversal | Đảo tác động bằng chứng từ/quy trình đảo hợp lệ | Khi dữ liệu đã tạo tác động cần được đảo có kiểm soát |
| Retry | Thực hiện lại một yêu cầu hoặc bước đã lỗi/chưa rõ kết quả | Sau khi xác định trạng thái trước đó và bảo đảm không tạo trùng |
| Reconciliation | Đối chiếu dữ liệu nguồn, đích và sổ kiểm soát | Trước khi ký xác nhận hoặc mở hệ thống |

Không đồng nhất rollback với việc xóa dữ liệu đích hoặc chạy migration lại. Dữ liệu đã nạp có thể đã tạo chứng từ, số dư hoặc tác động tích hợp. Phải giữ bằng chứng, xác định phạm vi bị ảnh hưởng và dùng cơ chế reset/reversal được hỗ trợ trong môi trường tương ứng.

### 2.1. Rollback không phải là thất bại của một cá nhân

Rollback là một phương án kiểm soát rủi ro của chương trình. Khi dữ liệu không đạt hoặc không còn đủ cửa sổ phục hồi, quyết định quay lui đúng lúc giúp bảo vệ hoạt động và dữ liệu. Không được trì hoãn quyết định chỉ để tránh báo cáo một lần diễn tập chưa đạt.

## 3. Nguyên tắc ra quyết định quay lui

Một quyết định rollback phải dựa trên bằng chứng và giới hạn thời gian đã xác định trước.

1. **Bảo toàn trước khi sửa:** giữ snapshot nguồn, bản sao lưu, log, mapping và trạng thái lượt chạy.
2. **Đúng theo từng đối tượng:** tổng số dư cân không thay thế việc đối chiếu từng khách hàng, nhà cung cấp, chứng từ, tài khoản và số lượng.
3. **Có chủ nghiệp vụ xác nhận:** Finance, Warehouse và các Process Owner phải ký phần dữ liệu thuộc trách nhiệm của họ.
4. **Có thời điểm quyết định cuối:** xác định trước thời gian cần để khôi phục, xác minh và dự phòng.
5. **Không đánh đổi tính đúng đắn lấy deadline:** không mở hệ thống với số dư sai, khóa sai hoặc ngoại lệ chưa được chấp thuận.
6. **Một hệ thống được chọn để nhận giao dịch:** quản lý giao dịch phát sinh trong thời gian gián đoạn để không nhập hai lần.
7. **Lưu riêng các loại bằng chứng:** quyết định của ban chỉ đạo, log kỹ thuật và xác nhận nghiệp vụ không thay thế lẫn nhau.

### 3.1. Điều kiện để tiếp tục cutover

Chỉ tiếp tục khi có đủ bằng chứng rằng dữ liệu đúng, các kiểm soát trọng yếu hoạt động, thời gian còn lại đủ cho các bước và dự phòng, người có thẩm quyền chấp nhận rủi ro còn lại. Nếu một điều kiện trọng yếu chưa đạt, phải đánh giá dừng, hoãn hoặc rollback theo ngưỡng đã phê duyệt.

~~~~mermaid
flowchart TD
    A["Chốt nguồn và bảo toàn restore point"] --> B["Nạp dữ liệu theo dependency"]
    B --> C{"Đối chiếu và kiểm soát trọng yếu đạt?"}
    C -->|Có| D{"Chủ nghiệp vụ và vận hành ký?"}
    D -->|Có| E["Ban chỉ đạo quyết định mở hệ thống"]
    D -->|Không| G["Hoãn và rollback theo kế hoạch"]
    C -->|Không| F{"Có thể sửa và xác minh trước rollback cutoff?"}
    F -->|Có| H["Forward fix có kiểm soát, giữ nguyên bằng chứng"]
    H --> C
    F -->|Không| G
    G --> I["Khôi phục, xác minh dữ liệu/quyền/kết nối"]
    I --> J["Mở lại hệ thống được chọn"]
~~~~

## 4. Governance và trách nhiệm

Quyền quyết định, quyền thực hiện và quyền xác nhận phải được phân định trước diễn tập.

| Vai trò | Trách nhiệm trong cutover/rollback |
| --- | --- |
| Cutover Manager | Điều phối lịch, dependency, checklist, thời điểm và báo cáo trạng thái |
| Trưởng vận hành | Đánh giá cửa sổ vận hành, thời gian phục hồi, nguồn lực và khả năng mở lại |
| Data/Migration Lead | Quản lý extract, mapping, run ID, log, tải dữ liệu và đối chiếu kỹ thuật |
| Trưởng tài chính | Xác nhận công nợ, số dư, sổ cái và khoản mở |
| Trưởng kho | Xác nhận số lượng, đơn vị, vị trí và giá trị tồn kho |
| Application/Infrastructure Lead | Khôi phục dịch vụ, xác minh ứng dụng, database, kết nối và job |
| Integration Lead | Dừng/mở interface, quản lý queue, đối soát thông điệp và retry |
| Security/IAM Lead | Xác nhận tài khoản, role, scope và quyền truy cập |
| Process Owner | Xác nhận quy trình và khả năng tiếp tục vận hành |
| Ban chỉ đạo | Quyết định go/no-go, hoãn hoặc rollback theo thẩm quyền |

Người chạy migration không tự xác nhận dữ liệu do mình nạp nếu quy trình yêu cầu kiểm tra độc lập. Người thực hiện khôi phục cần có người kiểm tra và xác nhận kết quả. Ban chỉ đạo ra quyết định cuối theo governance; không để một cá nhân kỹ thuật tự ý mở hệ thống hoặc kéo dài thời gian quyết định.

## 5. Thiết lập mốc chốt và đóng băng dữ liệu nguồn

Mốc chốt (freeze point/cutoff) xác định dữ liệu nào thuộc số dư mở đầu và giao dịch nào phát sinh sau thời điểm đó.

### 5.1. Freeze point

Với diễn tập CD-09:

- Công ty: CT09.
- Tiền tệ: VND.
- Mốc chốt nguồn: **20:00 ngày 30/09/2026**, giờ Việt Nam.
- Đích: môi trường thử có thể đặt lại.
- Các giá trị trong bộ số liệu: triệu đồng.

Tại mốc chốt, nhóm cutover phải:

1. Thông báo thời điểm ngừng giao dịch và phạm vi bị ảnh hưởng.
2. Dừng hoặc khóa nhập liệu theo kế hoạch.
3. Dừng scheduler, batch và interface có thể làm thay đổi dữ liệu nguồn.
4. Xác nhận queue đã được xử lý hoặc ghi nhận phần còn tồn.
5. Chụp số dư nguồn và danh sách khoản mở tại đúng cutoff.
6. Ghi timezone, thời điểm, người thực hiện và run ID.
7. Xác nhận bản backup/restore point có thể sử dụng.
8. Bảo vệ extract nguồn ở chế độ chỉ đọc hoặc cơ chế lưu trữ bất biến phù hợp.

### 5.2. Phân biệt dữ liệu chốt và giao dịch phát sinh sau chốt

Dữ liệu lúc 20:00 là baseline cho số dư mở đầu. Giao dịch phát sinh sau 20:00 phải được ghi nhận riêng theo quy tắc cutover. Không cộng một giao dịch phát sinh sau cutoff vào ảnh số dư nguồn lúc 20:00 vì sẽ làm mất khả năng đối chiếu và có thể ghi nhận hai lần.

## 6. Bảo toàn dữ liệu và bằng chứng

Bảo toàn dữ liệu gồm nhiều lớp; chỉ giữ một file export là chưa đủ.

### 6.1. Những gì cần giữ

- Snapshot hoặc extract nguồn tại cutoff.
- Backup/restore point và bằng chứng xác nhận khả năng khôi phục.
- Danh sách master data và khoản mở.
- Mapping source key → target key, phiên bản mapping và người phê duyệt.
- File đầu vào, checksum hoặc dấu nhận diện file theo công cụ.
- Run ID, batch ID, thời điểm bắt đầu/kết thúc và môi trường.
- Log từng đối tượng được tải, từ chối hoặc bỏ qua.
- Error/reject log và thông tin xử lý ngoại lệ.
- Báo cáo reconciliation trước và sau sửa.
- Người thực hiện, người kiểm tra và quyết định.
- Queue/interface state và giao dịch ngoại tuyến.
- Bản cấu hình, phiên bản chương trình và công cụ migration.

### 6.2. Không xóa dấu vết lượt chạy lỗi

Khi phát hiện R1 sai, phải giữ nguyên log R1. Đánh dấu hai dòng bị sai, liên kết chúng với báo cáo chênh lệch và phiên bản mapping đã sửa. Không ghi đè file log hoặc sửa dữ liệu lịch sử để làm như R1 chưa từng xảy ra.

### 6.3. Bảo vệ nguồn và đích

- Source snapshot là bằng chứng gốc, không chỉnh sửa trực tiếp.
- Target test có thể đặt lại nhưng phải theo thủ tục đã phê duyệt.
- Tách file đầu vào, file đã chuẩn hóa và kết quả tải.
- Không dùng chung ID lượt chạy cho hai lần nạp.
- Giới hạn quyền truy cập và ghi nhận ai đã tải/xem dữ liệu.
- Không đưa dữ liệu nhạy cảm vào log nếu không cần.
- Kiểm tra bản sao lưu thực sự có thể restore; trạng thái “backup completed” chưa tự chứng minh phục hồi thành công.

## 7. Quản lý phương án và công cụ migration riêng biệt

Trong CD-09 có hai phương án thử với công cụ và nhật ký riêng. Phải quản lý chúng như hai luồng thực hiện độc lập:

- Mỗi phương án có kế hoạch, cấu hình, run ID, file đầu vào, log và bằng chứng riêng.
- Không trộn log hoặc kết quả của phương án này vào phương án kia.
- Không chạy đồng thời hai phương án trên cùng bộ dữ liệu đích nếu chưa có môi trường riêng và kế hoạch được phê duyệt.
- Không dùng Migration Cockpit để nạp lại vào hệ thống vừa được chuyển đổi bằng phương án khác.
- Khi đổi phương án, xác định rõ môi trường đích, trạng thái dữ liệu và thủ tục reset/restore trước khi bắt đầu.

Mục đích là giữ được khả năng truy vết: biết dữ liệu được tạo bởi công cụ nào, ở lượt nào và theo mapping version nào. Việc đổi công cụ không làm mất nghĩa vụ đối chiếu hoặc cho phép nạp chồng.

## 8. Trình tự tải và dependency

Thứ tự tải phụ thuộc quan hệ dữ liệu. Master data và khóa tham chiếu phải sẵn sàng trước các khoản mở phụ thuộc vào chúng.

Một trình tự tham chiếu:

1. Chốt nguồn, xác nhận extract và backup.
2. Chuẩn hóa source key và kiểm tra uniqueness.
3. Tải hoặc xác nhận business partner/master data.
4. Tải các tài khoản, tổ chức và cấu trúc liên quan.
5. Tải số dư và khoản mở theo thiết kế migration.
6. Tải tồn kho theo plant/storage location/material/batch.
7. Tải tài sản và các giá trị liên quan.
8. Tải tiền gửi và đối chiếu ngân hàng.
9. Đối chiếu subledger với GL và báo cáo tổng.
10. Kiểm tra quyền, interface, job và quy trình vận hành.

Trình tự cụ thể phải theo dependency của công cụ và thiết kế đã duyệt. Không tải khoản mở khi business partner đích chưa tồn tại hoặc chưa đúng khóa. Không tạo số dư GL tổng thêm lần nữa nếu các khoản mở đã tự tạo số dư tài khoản đối chiếu.

## 9. Bộ số liệu chốt của CT09

Các giá trị sau là dữ liệu mô phỏng, đơn vị **triệu VND**.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn tại cutoff |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn tại cutoff |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 9.1. Bảng cân đối thử

**Bên Nợ:**

- Phải thu: 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.
- **Tổng Nợ: 350.**

**Bên Có:**

- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.
- **Tổng Có: 350.**

Bảng cân đối thử cân: Nợ 350 = Có 350 triệu VND.

### 9.2. Không cộng trùng giá trị tài sản

FA-01 có nguyên giá 120 và hao mòn lũy kế 30, nên giá trị còn lại là 90. Giá trị 90 trong bảng tài sản nguồn là giá trị ròng để kiểm tra sổ tài sản. Không ghi thêm 90 vào sổ cái ngoài nguyên giá 120 và hao mòn 30.

### 9.3. Không nhập trùng số dư GL và khoản mở

Nếu tải các khoản mở AR/AP và chúng tạo số dư tài khoản đối chiếu theo cấu hình ERP, không nhập thêm tổng số dư GL tương ứng. Nếu vừa tải khoản mở vừa nạp số dư tổng, AR/AP có thể bị ghi nhận hai lần dù từng file riêng đều có vẻ hợp lệ.

## 10. Đối chiếu theo từng đối tượng, không chỉ tổng số

Một bảng cân đối thử cân không chứng minh mapping đúng. Phải kiểm tra theo khóa nguồn, khóa đích, đối tác, chứng từ, hạn thanh toán, tài khoản, số lượng và giá trị.

### 10.1. Quy tắc đối chiếu

Với mỗi khoản mở:

- Một source key phải ánh xạ tới đúng một target key.
- Target key phải thuộc đúng đối tác/pháp nhân.
- Số tiền và tiền tệ phải khớp.
- Chứng từ nguồn và tham chiếu đích phải truy vết được.
- Ngày đến hạn và trạng thái thanh toán phải giữ đúng.
- Tài khoản đối chiếu phải đúng.
- Không thiếu, không trùng và không tạo dòng ngoài danh sách nguồn.

Với tồn kho:

- Material, plant, storage location, batch/serial và UoM phải khớp.
- Số lượng và giá trị phải đối chiếu.
- Không chỉ so tổng giá trị toàn kho.

Với tài sản:

- Nguyên giá, hao mòn lũy kế, ngày bắt đầu khấu hao và giá trị còn lại phải đối chiếu.
- Không nhập trùng giá trị ròng vào GL.

### 10.2. Delta theo quy ước đích trừ nguồn

Sử dụng quy ước:

`Delta = Giá trị đích - Giá trị nguồn`

Delta phải bằng 0 ở từng đối tượng và thuộc tính trọng yếu theo yêu cầu của bài thử. Tổng delta bằng 0 không đủ nếu các khoản đã bị chuyển nhầm đối tác.

## 11. Lỗi R1: hai khách hàng bị hoán đổi khóa

### 11.1. Nguyên nhân

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách hàng A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

- AR-01 (80 triệu, khách A-09) sang BP-B.
- AR-02 (50 triệu, khách B-09) sang BP-A.

R1 vẫn có hai khoản phải thu và tổng phải thu vẫn là 130 triệu. Tổng GL vẫn cân, nhưng khoản quá hạn của khách A-09 bị gán sang khách B-09.

### 11.2. Bảng chênh lệch R1

| Đối tác | Số dư nguồn đúng | Số dư R1 tại đích | Delta đích - nguồn |
| --- | ---: | ---: | ---: |
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

Tổng phải thu không đổi vì hai khoản bị hoán đổi. Tuy nhiên, delta theo đối tác khác 0. Điều này làm sai tuổi nợ, hạn thanh toán, nhắc nợ và trách nhiệm chăm sóc khách hàng.

### 11.3. Vì sao R1 không được ký

- AR-01 không còn thuộc BP-A.
- AR-02 không còn thuộc BP-B.
- Khoản quá hạn ngày 25/09 bị gán nhầm khách hàng.
- Mapping source key → target key sai.
- Điều kiện “không lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào” không đạt.

Không được dùng việc tổng AR 130 hoặc GL cân 350/350 để bỏ qua sai lệch. R1 là lượt lỗi cần được giữ bằng chứng và không được chấp nhận làm số dư mở đầu.

## 12. Bảo toàn R1 và chuẩn bị chạy lại R2

Khi phát hiện lỗi tại thời điểm đối chiếu R1:

1. Dừng các bước phụ thuộc vào dữ liệu sai.
2. Giữ nguyên log, file đầu vào, mapping version và kết quả R1.
3. Đánh dấu rõ hai dòng AR-01 và AR-02 bị sai.
4. Lập báo cáo chênh lệch theo BP-A/BP-B và lưu bằng chứng.
5. Sửa quy tắc chuẩn hóa và bảng mapping; yêu cầu kiểm tra độc lập.
6. Xác định dữ liệu R1 đã tạo tác động nào ở đích.
7. Dùng thủ tục reset hoặc reversal hợp lệ trong môi trường thử.
8. Xác nhận trạng thái đích đã sạch hoặc đã được đảo đúng trước khi nạp lại.
9. Tạo run ID mới cho R2.
10. Đối chiếu kết quả R2 từ đầu, không lấy tổng R1 làm bằng chứng cho R2.

Không xóa log R1, không sửa trực tiếp bảng nghiệp vụ và không nạp chồng hai khoản AR mới lên các dòng sai. Mục tiêu là giữ được lịch sử lỗi và bảo đảm R2 có một bộ dữ liệu đầu ra duy nhất.

## 13. Điều kiện chấp nhận R2

R2 phải chạy lại cùng đầu vào sau khi mapping đã sửa đúng:

- AR-01 → BP-A, 80 triệu, khách A-09, hạn 25/09.
- AR-02 → BP-B, 50 triệu, khách B-09, hạn 12/10.
- AP-01 → BP-C, 70 triệu.
- ST-01 → PL1/K01/M01/L01, 100 chiếc, 60 triệu.
- FA-01 → TS-01, nguyên giá 120, hao mòn 30, giá trị ròng 90.
- BK-01 → NH-01, 40 triệu.

### 13.1. Tiêu chí R2

- Chỉ có một dòng đích cho mỗi source key theo thiết kế.
- Không có khoản AR/AP trùng.
- Không lệch khóa, đối tác, số lượng hoặc tiền.
- Hạn thanh toán và trạng thái quá hạn được giữ đúng.
- Tồn kho có đúng vị trí, UoM, số lượng và giá trị.
- Tài sản giữ đúng nguyên giá và hao mòn.
- Tiền gửi khớp sao kê.
- GL cân theo cấu trúc đã thống nhất.
- Không nạp thêm số dư tổng trùng với khoản mở đã tạo số dư đối chiếu.
- Log và báo cáo reconciliation có thể truy vết về R2.

### 13.2. Đối chiếu trước khi ký

Trưởng tài chính kiểm tra AR/AP theo đối tác, chứng từ, hạn thanh toán và tài khoản; đối chiếu GL và báo cáo tổng. Trưởng kho xác nhận số lượng, vị trí và giá trị. Không ký chỉ dựa trên ảnh chụp tổng số dư.

## 14. Nhánh thử riêng: BP-B thiếu trường bắt buộc

Ngoài luồng R2 chính, cần một nhánh thử riêng để xác nhận hành vi khi business partner BP-B thiếu trường bắt buộc.

- Tạo bộ dữ liệu thử riêng, không sửa bộ R2 chính.
- Bỏ trường bắt buộc của BP-B theo kịch bản.
- Chạy bước tải BP-B và quan sát kết quả reject.
- Xác nhận đối tượng không được tạo ở trạng thái thiếu dữ liệu.
- Xác nhận AR-02 phụ thuộc BP-B bị giữ hoặc từ chối theo quy tắc dependency; không tạo khoản phải thu mồ côi.
- Lưu reason code, error log, source key và run ID.
- Bổ sung dữ liệu BP-B đúng chuẩn trong bộ thử riêng.
- Tải lại theo thứ tự phụ thuộc và xác nhận chỉ một BP-B cùng một AR-02 hợp lệ.

Nhánh này kiểm tra validation và dependency. Không cộng kết quả hoặc số lượng của nhánh lỗi vào tổng số liệu R2 chính. Không dùng việc BP-B bị từ chối ở nhánh thử để kết luận R2 chính đã tải thiếu.

## 15. Giao dịch thử sau R2: thu 20 triệu từ AR-01

Trong bản sao sau R2, thực hiện giao dịch thử thu 20 triệu cho AR-01 để xác minh khoản mở, đối tác và tiền gửi liên kết đúng.

| Chỉ tiêu | Trước giao dịch thử | Sau thu 20 triệu |
| --- | ---: | ---: |
| AR-01 tại BP-A | 80 | 60 |
| AR-02 tại BP-B | 50 | 50 |
| Tổng AR | 130 | 110 |
| Tiền gửi NH-01 | 40 | 60 |

Sau giao dịch:

- BP-A còn 60 triệu.
- BP-B còn 50 triệu.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Giao dịch thu 20 triệu phải liên kết đúng AR-01/BP-A và chứng từ thu.
- Sổ cái phải phản ánh giảm phải thu và tăng tiền tương ứng.

Đây là giao dịch thử trên bản sao sau R2. Phải loại giao dịch này khỏi biên bản số dư lúc chốt 20:00 ngày 30/09/2026. Không sửa ngược snapshot nguồn để đưa giao dịch thử vào baseline.

## 16. Tính ngược rollback window và điểm quyết định cuối

Quyết định quay lui cần dựa trên tổng thời gian khôi phục, xác minh và dự phòng, không dựa vào cảm giác còn “một chút thời gian”.

### 16.1. Dữ kiện thời gian CD-09

- Hạn đưa hệ thống đã xác minh trở lại phục vụ: **00:00 ngày 01/10/2026**.
- Khôi phục: **45 phút**.
- Xác minh sau khôi phục: **15 phút**.
- Dự phòng: **15 phút**.

Tổng cửa sổ cần giữ:

`45 + 15 + 15 = 75 phút`

Tính ngược từ 00:00:

`00:00 - 75 phút = 22:45 ngày 30/09/2026`

Vì vậy, **22:45 là mốc quyết định rollback cuối cùng** nếu phải bảo đảm khôi phục, xác minh và còn 15 phút dự phòng trước khi mở lại.

### 16.2. Ước lượng tiếp tục sửa R1

Tại 22:10, nhóm ước lượng:

- Sửa mapping và chạy R2: 40 phút.
- Kiểm chứng R2: 20 phút.
- Kết quả chỉ được xác nhận lúc **23:10**.

Nếu tiếp tục và chờ tới 23:10 mới quyết định rollback, thời gian còn lại tới 00:00 chỉ là 50 phút. Trong khi khôi phục và xác minh cần 60 phút, chưa tính 15 phút dự phòng. Không còn đủ cửa sổ rollback.

### 16.3. Quy tắc quyết định

- Không chờ tới 23:10 để xem R2 có thành công hay không trong lượt diễn tập này.
- Nếu tiếp tục, phải chấp nhận mất khả năng đáp ứng thời hạn phục hồi đã cam kết.
- Khi không còn đủ cửa sổ dự phòng hoặc chủ nghiệp vụ không chấp nhận dữ liệu R1, chuyển sang quyết định hoãn/rollback.
- Bắt đầu khôi phục **trước hoặc tại 22:45**, không muộn hơn.
- Mốc 22:45 là hạn cuối đã tính, không phải thời điểm bắt đầu cân nhắc.

## 17. Diễn biến quyết định của lượt diễn tập CD-09

| Giờ Việt Nam | Sự kiện | Bằng chứng/ý nghĩa |
| --- | --- | --- |
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi | Baseline và restore point được xác lập |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master data, số dư và khoản mở theo dependency | Các bước migration theo phương án thử |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi | R1 không đạt điều kiện ký |
| 22:10 | Ước lượng sửa và chạy R2 40 phút, kiểm chứng 20 phút | Dự kiến chỉ xác nhận lúc 23:10 |
| Trước/tại 22:45 | Trưởng vận hành báo không còn cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục | Giữ được 45 phút restore + 15 phút verify + 15 phút buffer |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Không mở hệ thống trên dữ liệu chưa được chấp nhận |

Tình huống này minh họa quyết định đúng: không cố tiếp tục chỉ vì có thể sửa được mapping. Dữ liệu R1 chưa được chủ nghiệp vụ ký, còn R2 không thể hoàn tất xác minh trong cửa sổ an toàn. Hoãn và khôi phục là quyết định bảo toàn hoạt động và dữ liệu.

## 18. Quy trình rollback và xác minh sau khôi phục

### 18.1. Trước khi khôi phục

1. Ban chỉ đạo ghi quyết định hoãn/rollback, thời điểm và phạm vi.
2. Cutover Manager thông báo dừng các bước chuyển đổi.
3. Integration Lead giữ hoặc dừng queue theo runbook; không để thông điệp tiếp tục ghi vào hệ thống chưa được chọn.
4. Data/Migration Lead bảo toàn R1, file, mapping, log và báo cáo sai lệch.
5. Trưởng vận hành xác nhận restore point và người thực hiện.
6. Ghi nhận các giao dịch phát sinh trong thời gian chuyển đổi, bao gồm OFF-09.

### 18.2. Thực hiện khôi phục

- Thực hiện theo runbook đã diễn tập.
- Dùng đúng restore point đã xác nhận.
- Ghi thời điểm bắt đầu/kết thúc từng bước.
- Có người thực hiện và người kiểm tra độc lập.
- Không xóa bằng chứng hoặc log của lượt migration.
- Không mở lại scheduler/interface trước khi xác minh trạng thái.
- Nếu khôi phục không đạt, kích hoạt escalation và phương án liên tục kinh doanh đã phê duyệt.

### 18.3. Xác minh sau khôi phục

- Ứng dụng và database hoạt động.
- Số dư nguồn hoặc trạng thái phục hồi khớp restore point.
- Người dùng đăng nhập và quyền đúng.
- Interface, scheduler và queue ở trạng thái được kiểm soát.
- Không có giao dịch đích chưa rõ làm ảnh hưởng hệ thống được chọn.
- Báo cáo kiểm tra và sign-off được lưu.
- Còn đủ thời gian dự phòng theo kế hoạch.

Không chỉ xác nhận dịch vụ trả HTTP hoặc màn hình đăng nhập được. Hệ thống phải ở trạng thái dữ liệu và vận hành có thể chấp nhận.

## 19. Diễn tập độc lập tiếp theo và điều kiện phê duyệt

Ở lần diễn tập độc lập tiếp theo, dữ liệu R2 đúng khóa và giao dịch thử hoàn tất trước **22:35**. Đây là một lần diễn tập riêng, không phải phần tiếp tục của lượt đã rollback.

Chỉ được phê duyệt khi có đủ xác nhận:

- Số dư và khoản mở đúng, không có lệch khóa/số lượng/tiền.
- Finance ký đối chiếu công nợ và GL.
- Warehouse ký số lượng và giá trị.
- Phân quyền và tài khoản được xác nhận.
- Kết nối và interface hoạt động.
- Backup/restore và khả năng phục hồi được xác nhận.
- Nhân sự trực, đầu mối hỗ trợ và escalation sẵn sàng.
- Các tác vụ nền và queue có lịch mở lại.
- Giao dịch ngoại tuyến được quản lý để nhập đúng một lần.
- Ban chỉ đạo có đủ bằng chứng để ra quyết định.

R2 hoàn tất trước 22:35 là điều kiện thời gian của lần diễn tập tiếp theo, nhưng không tự động thay thế các điều kiện dữ liệu, quyền, kết nối, phục hồi và nhân sự.

## 20. Xử lý giao dịch ngoại tuyến OFF-09

Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55**, trong thời gian cutover đang diễn ra. Đây là giao dịch sau cutoff 20:00, vì vậy:

- Không cộng OFF-09 vào ảnh chốt số dư nguồn lúc 20:00.
- Ghi nhận thông tin và bằng chứng phát sinh offline: mã đơn, thời điểm, người tạo, nội dung và trạng thái.
- Khi hệ thống được mở lại, xác định hệ thống được chọn để tiếp nhận giao dịch.
- Nhập OFF-09 đúng một lần trên hệ thống đó.
- Dùng mã tham chiếu OFF-09 để kiểm tra duplicate trước khi nhập hoặc retry.
- Đối chiếu kết quả sau nhập với bản ghi offline.
- Nếu hệ thống nguồn được chọn sau rollback, nhập tại nguồn; nếu hệ thống đích được chọn sau go-live, nhập tại đích.
- Theo dõi OFF-09 sau khi mở giao dịch và lưu người thực hiện/kiểm tra.

Không nhập OFF-09 vào cả nguồn và đích rồi hy vọng đối soát sau. Không gộp giao dịch này vào baseline 20:00. Nếu không xác định được hệ thống được chọn hoặc trạng thái nhập trước đó, giữ giao dịch trong danh sách chờ xác minh, không tạo bản ghi thứ hai.

## 21. Bàn giao dữ liệu và bằng chứng

### 21.1. Ba loại hồ sơ phải phân biệt

**Biên bản quyết định dự án**

- Go/no-go/hoãn/rollback.
- Người có thẩm quyền và thời điểm quyết định.
- Lý do, dữ kiện và rủi ro.
- Phạm vi bị ảnh hưởng.
- Hành động tiếp theo và điều kiện mở lại.

**Nhật ký kỹ thuật**

- Run ID, batch ID, công cụ và phiên bản.
- File, checksum hoặc dấu nhận diện.
- Mapping version và các khóa sai/đúng.
- Thời điểm từng bước, lỗi và kết quả.
- Backup/restore, interface, queue, job và trạng thái hệ thống.

**Xác nhận nghiệp vụ**

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký số lượng và giá trị.
- Trưởng vận hành xác nhận thời gian và khả năng phục hồi.
- Chủ nghiệp vụ xác nhận các khoản mở và quy trình liên quan.
- Ban chỉ đạo ký quyết định cuối.

Một log kỹ thuật không thay thế chữ ký xác nhận nghiệp vụ. Một biên bản ban chỉ đạo cũng không thay thế báo cáo reconciliation chi tiết.

### 21.2. Danh mục bằng chứng tối thiểu

- Mã lượt chạy và thời điểm.
- Source key sai và target key sai.
- Source key đúng và target key đúng.
- Báo cáo chênh lệch trước/sau.
- Người thực hiện và người kiểm tra.
- Quyết định của ban chỉ đạo.
- Bằng chứng khôi phục và xác minh.
- Chữ ký Finance, Warehouse và Operations.
- Trạng thái OFF-09.
- Trạng thái interface, scheduler, queue và số dư sau khi mở lại.

## 22. Bộ kiểm thử cutover/rollback tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| CUT-01 | Chốt nguồn lúc 20:00 ngày 30/09 | Snapshot, timezone, số dư và người xác nhận được lưu |
| CUT-02 | Dừng interface và batch | Không có giao dịch ngoài kiểm soát làm thay đổi baseline |
| CUT-03 | Kiểm tra backup/restore point | Có bằng chứng khôi phục được và thời gian thực tế |
| CUT-04 | Chuẩn hóa A-09/B-09 thành cùng khóa | Validation phát hiện collision trước khi nạp |
| CUT-05 | Chạy R1 với mapping AR bị hoán đổi | Reconciliation phát hiện BP-A -30, BP-B +30 dù tổng AR 130 |
| CUT-06 | Kiểm tra bảng cân đối thử R1 | Nợ/Có 350/350 nhưng vẫn fail do sai đối tác |
| CUT-07 | Bảo toàn log R1 và đánh dấu hai dòng sai | Log không bị ghi đè; có reference tới exception |
| CUT-08 | Reset/reversal trước R2 | Đích không còn tác động R1 chưa xử lý; không nạp chồng |
| CUT-09 | Chạy R2 đúng mapping | Một dòng cho mỗi source key, đúng partner, amount, due date và account |
| CUT-10 | Bỏ trường bắt buộc của BP-B trong nhánh riêng | BP-B bị reject; AR-02 không thành khoản mồ côi |
| CUT-11 | Tải lại BP-B sau khi sửa dữ liệu | Đúng dependency và không tạo duplicate |
| CUT-12 | Thu thử 20 triệu cho AR-01 trên bản sao sau R2 | BP-A còn 60, BP-B 50, NH-01 tăng 40 lên 60 |
| CUT-13 | Tính rollback deadline | 45+15+15 phút; quyết định cuối 22:45 |
| CUT-14 | Tiếp tục R2 dự kiến tới 23:10 | Cảnh báo không còn đủ cửa sổ rollback trước 00:00 |
| CUT-15 | Rollback bắt đầu trước/tại 22:45 | Khôi phục, xác minh và giữ 15 phút dự phòng |
| CUT-16 | Mở lại hệ thống sau khôi phục | App, DB, quyền, interface, queue và số dư được xác nhận |
| CUT-17 | Nhập OFF-09 sau khi mở lại | Một giao dịch duy nhất trên hệ thống được chọn; không vào snapshot 20:00 |
| CUT-18 | Diễn tập độc lập R2 hoàn tất trước 22:35 | Chỉ đề xuất go-live khi mọi điều kiện còn lại đều đạt |

## 23. Bài tập thực hành

### Đề bài CD-09

Công ty CT09 dùng VND, chốt dữ liệu nguồn lúc 20:00 ngày 30/09/2026. Bộ dữ liệu gồm:

| Khóa nguồn | Khóa đích | Loại | Giá trị (triệu VND) |
| --- | --- | --- | ---: |
| AR-01 | BP-A | Phải thu, A-09, hạn 25/09 | 80 |
| AR-02 | BP-B | Phải thu, B-09, hạn 12/10 | 50 |
| AP-01 | BP-C | Phải trả | 70 |
| ST-01 | PL1/K01/M01/L01 | Tồn kho, 100 chiếc × 600.000 | 60 |
| FA-01 | TS-01 | Tài sản, nguyên giá 120, hao mòn 30 | 90 ròng |
| BK-01 | NH-01 | Tiền gửi đã đối chiếu | 40 |

Bảng cân đối thử có Nợ 350 và Có 350: Nợ gồm AR 130, tồn 60, nguyên giá tài sản 120, tiền 40; Có gồm hao mòn 30, AP 70 và vốn 250. Không cộng thêm 90 giá trị ròng tài sản vào GL; không nạp trùng tổng số dư GL nếu khoản mở tạo số dư đối chiếu.

Ở R1, chuẩn hóa sai làm A-09 và B-09 cùng thành khóa 09; mapping bị hoán đổi AR-01 sang BP-B, AR-02 sang BP-A. Tổng AR vẫn 130 và GL vẫn cân nhưng BP-A lệch -30, BP-B lệch +30 theo quy ước đích trừ nguồn. Khoản quá hạn thuộc sai khách hàng.

Timeline: chốt 20:00–20:30; tải 20:30–21:40; đối chiếu R1 21:40–22:10; R2 dự kiến 40 phút và xác minh 20 phút, hoàn tất 23:10. Hạn mở lại là 00:00. Rollback cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng; mốc quyết định cuối là 22:45. Chủ nghiệp vụ không ký R1 và trưởng vận hành xác nhận không còn cửa sổ dự phòng nếu chờ R2 tới 23:10. OFF-09 phát sinh lúc 21:55.

**Yêu cầu:**

1. Tính và giải thích vì sao R1 vẫn cân tổng nhưng không được ký.
2. Lập bảng delta theo BP-A và BP-B.
3. Nêu dữ liệu và log phải giữ trước khi reset/reversal.
4. Thiết kế thứ tự sửa mapping và chạy R2 sao cho không nạp chồng.
5. Tính ngược mốc rollback cuối cùng và giải thích vì sao không chờ 23:10.
6. Nêu các bước xác minh sau khôi phục trước khi mở hệ thống.
7. Xử lý nhánh BP-B thiếu trường bắt buộc mà không làm sai R2 chính.
8. Đối chiếu giao dịch thu 20 triệu trên bản sao sau R2.
9. Xử lý OFF-09 đúng một lần và tách khỏi snapshot 20:00.
10. Liệt kê bằng chứng và người ký trước quyết định cuối.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- R1: BP-A nhận 50 thay vì 80 nên delta -30; BP-B nhận 80 thay vì 50 nên delta +30. Tổng delta bằng 0 nhưng sai đối tác và sai tuổi nợ.
- Tổng Nợ/Có 350/350 không chứng minh mapping đúng.
- Giữ snapshot nguồn, backup/restore point, file, mapping version, run ID, log R1, hai dòng sai và reconciliation.
- Reset hoặc reversal theo thủ tục được hỗ trợ trước khi R2; không nạp chồng hai khoản mới.
- Rollback window là 75 phút; 00:00 trừ 75 phút bằng 22:45.
- Nếu đợi xác minh R2 lúc 23:10, còn 50 phút tới deadline, không đủ 45+15 phút khôi phục/xác minh và 15 phút dự phòng.
- Thu 20 triệu: AR-01/BP-A còn 60, BP-B còn 50, NH-01 tăng từ 40 lên 60; giao dịch chỉ ở bản sao sau R2.
- OFF-09 không nằm trong snapshot 20:00; sau khi mở lại chỉ nhập một lần trên hệ thống được chọn.
- Chữ ký: Finance cho công nợ/GL; Warehouse cho lượng/giá trị; Operations cho thời gian/khôi phục; Steering Committee cho quyết định cuối.

</details>

## 24. Checklist trước khi kết thúc cutover

- [ ] Freeze point, timezone và thời điểm chốt được xác nhận.
- [ ] Giao dịch, batch, scheduler và interface được dừng/kiểm soát đúng kế hoạch.
- [ ] Snapshot nguồn và restore point được lưu, khả năng phục hồi đã xác minh.
- [ ] Mapping version, source key, target key và run ID được lưu.
- [ ] Log lượt chạy lỗi được giữ nguyên.
- [ ] Không dùng tổng số dư cân để thay thế đối chiếu theo đối tượng.
- [ ] AR/AP khớp đối tác, chứng từ, hạn thanh toán, tài khoản và tiền.
- [ ] Tồn kho khớp vị trí, UoM, số lượng và giá trị.
- [ ] Tài sản khớp nguyên giá, hao mòn và giá trị ròng.
- [ ] Không nhập trùng số dư GL và khoản mở.
- [ ] Reset/reversal được thực hiện trước khi chạy lại.
- [ ] R2 có một dòng đúng cho mỗi source key.
- [ ] Nhánh BP-B thiếu trường bắt buộc được test riêng.
- [ ] Giao dịch thử thu 20 triệu không nằm trong snapshot 20:00.
- [ ] Rollback window được tính ngược và mốc 22:45 được bảo vệ.
- [ ] Quyết định rollback/hoãn có người có thẩm quyền và timestamp.
- [ ] Hệ thống sau khôi phục được xác minh về dữ liệu, quyền và kết nối.
- [ ] OFF-09 được nhập đúng một lần trên hệ thống được chọn.
- [ ] Finance, Warehouse và Operations ký phần trách nhiệm của mình.
- [ ] Ban chỉ đạo ký quyết định cuối và lưu hồ sơ bàn giao.

**Điểm cần ghi nhớ:** quyết định rollback phải được đưa ra khi vẫn còn đủ thời gian để khôi phục, xác minh và giữ dự phòng. Dữ liệu phải được bảo toàn từ snapshot nguồn tới từng run ID, mapping, log và báo cáo đối chiếu. R1 có thể cân tổng nhưng vẫn sai đối tác; vì vậy chỉ được tiếp tục khi từng khoản mở, số lượng, giá trị, quyền, kết nối và khả năng phục hồi đều có bằng chứng. Giao dịch phát sinh sau cutoff như OFF-09 phải được theo dõi riêng và nhập đúng một lần sau khi hệ thống được chọn mở lại.

