# Kiểm tra quy tắc quyết toán lệnh và số tiền chuyển về trung tâm chi phí của thiết bị

## 1. Mục tiêu và phạm vi

Một lệnh bảo trì có số dư bằng 0 chưa đủ để kết luận quyết toán đúng. Chi phí có thể đã chuyển hết nhưng chuyển sai nơi nhận, thiếu một chứng từ dịch vụ, hoặc bị ghi hai lần trước khi chuyển.

Bài này thuộc SAP Functional, chương quản lý bảo trì SAP EAM/PM. Người học sẽ lập bằng chứng cho ba câu hỏi:

1. **Chuyển từ đâu, đến đâu?** Đúng lệnh PM-22 của thiết bị EQ-01, đúng trung tâm chi phí nhận CC-01 theo tình huống.
2. **Chuyển bao nhiêu?** Xuất phụ tùng trừ hàng trả lại, cộng công thực tế và dịch vụ đã ghi nhận, không dùng số đặt trước thay chi phí.
3. **Đã chuyển đủ chưa?** Đối chiếu chi phí nguồn, chứng từ quyết toán, khoản nhận tại CC-01 và số dư còn lại trên PM-22 trong cùng phạm vi báo cáo.

Đây là bài thực hành bằng dữ liệu giả lập của nhà máy NM01, tháng 06/2026, giờ Việt Nam; mọi số tiền là đồng Việt Nam, bỏ qua thuế. Chỉ dùng nhánh bảo trì của tình huống NM-06. Không cộng chi phí PM-22 vào các lệnh sản xuất hay mẻ phối trộn độc lập.

Các thao tác dưới đây là thiết kế kiểm thử cho hệ thống đào tạo hoặc bản sao được phép sử dụng, không phải xác nhận đã chạy trên một hệ thống SAP thật.

## 2. Hồ sơ đầu vào của PM-22

Thiết bị EQ-01 nằm tại vị trí FL-01, có mốc bảo dưỡng 2.000 giờ. Số đo 2.001 giờ được đo lúc 16:00 ngày 21/06 nhưng nhập bù lúc 08:00 ngày 22/06. Lượt kiểm tra 08:15 ngày 22/06 mới thấy thiết bị đã đến hạn. Từ thông báo BT-22, doanh nghiệp thực hiện lệnh PM-22 trong khoảng dừng bảo trì được duyệt 12:00–13:00 ngày 22/06.

Những dữ kiện ảnh hưởng trực tiếp đến quyết toán:

| Khoản mục | Dữ kiện cần giữ nguyên | Bằng chứng cần truy |
|---|---|---|
| Phụ tùng | Đặt trước và xuất 2 chiếc, giá 150.000 đồng/chiếc; sau đó trả 1 chiếc | Dự trữ, chứng từ xuất, chứng từ trả và tham chiếu PM-22 |
| Công nội bộ | 1,5 giờ × 200.000 đồng/giờ | Xác nhận công, đơn giá áp dụng, dòng phân bổ hoạt động |
| Thời gian chuẩn bị | 30 phút trong tổng 1,5 giờ, thực hiện ngoài giờ dừng máy | Phân biệt thời gian công với thời gian dừng thiết bị |
| Dịch vụ ngoài | 250.000 đồng, được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ | Hồ sơ dịch vụ và dòng chi phí liên quan |
| Hóa đơn dịch vụ | Nếu chi phí đã ghi khi nghiệm thu, hóa đơn khớp không được tăng chi phí lần nữa | Đối chiếu hóa đơn với nghiệm thu và bút toán đã có |
| Nơi nhận | CC-01 | Quy tắc quyết toán thực tế của PM-22 và bằng chứng phê duyệt |

Tình huống chỉ định CC-01 là nơi nhận chi phí. Nó **không cung cấp ảnh chụp dữ liệu chủ** để chứng minh trường cost center hiện tại của EQ-01 đã là CC-01. Trong bài thực hành, phải kiểm tra điều này; không tự ghi vào biên bản rằng dữ liệu chủ đã đúng khi chưa có bằng chứng.

Tương tự, chưa có số chứng từ SAP, loại lệnh, mã tài khoản, controlling area, ledger hay biến thể năm tài chính cụ thể. Các ô này phải lấy từ hệ thống thử hoặc ghi rõ “chưa được cung cấp”, không tự tạo số chứng từ rồi coi là kết quả hệ thống.

## 3. Hiểu luồng chi phí trước khi kiểm tra cấu hình

### 3.1. Lệnh là nơi tập hợp; quyết toán là chuyển chi phí

Trong mô hình bảo trì này, PM-22 tập hợp chi phí của công việc. Quyết toán ghi giảm trên lệnh và đưa chi phí sang đối tượng nhận; không phải trả tiền cho nhà cung cấp. Hoàn tất kỹ thuật cũng không tự chứng minh chi phí đã chuyển. SAP phân biệt bước hoàn tất kỹ thuật, quyết toán và hoàn tất nghiệp vụ. Xem [SAP Learning: Settlement](https://learning.sap.com/courses/customizing-in-sap-s-4hana-asset-management/settlement_c40717b8-4eb7-4b1d-a659-e1512361b1ca).

Sơ đồ của riêng bài thử:

```text
Xuất 2 phụ tùng ──┐
Trả 1 phụ tùng ───┤
Công 1,5 giờ ─────┼──> PM-22 ── quyết toán ──> CC-01
Dịch vụ ngoài ────┘       │
                          └── còn lịch sử chi phí để truy nguyên
```

Không tính “chi phí nhà máy” bằng cách cộng cả chi phí gốc trên PM-22 lẫn số đã chuyển về CC-01. Đó là hai góc nhìn của cùng luồng chi phí, không phải hai lần tiêu dùng nguồn lực.

### 3.2. Ba lớp cần phân biệt

| Lớp kiểm tra | Câu hỏi cho PM-22 | Dấu hiệu cần thu thập |
|---|---|---|
| Settlement profile | Loại đối tượng cost center có được phép nhận không? | Profile gắn với lệnh/loại lệnh và điều kiện áp dụng |
| Settlement rule, gồm các distribution rule | CC-01 có thực sự là nơi nhận trong phạm vi đang chạy không? | Receiver, phần chia, loại quyết toán và hiệu lực |
| Allocation structure | Chi phí nguồn được trình bày qua cost element/tài khoản quyết toán như thế nào? | Ánh xạ khoản nguồn và khoản quyết toán thực tế |

SAP giải thích vai trò của allocation structure là xác định cách ánh xạ cost element nguồn sang cost element quyết toán hoặc giữ nguyên cost element phù hợp. Không nên nhầm nó với việc chọn CC-01 làm receiver. Xem [SAP Learning: Explaining Periodic Credit Postings](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/explaining-periodic-credit-postings).

Trong bài này, không cần tự đặt một mã profile hay mã tài khoản chuẩn. Cần chứng minh cấu hình đang được dùng bao phủ đúng chi phí PM-22 và đưa chúng đến đúng nơi được phê duyệt.

## 4. Kiểm tra nơi nhận: đừng chỉ nhìn tên trung tâm chi phí

### 4.1. Lập chuỗi đối chiếu đối tượng

Người kiểm tra lập một bảng với các ô sau:

| Liên kết | Giá trị kỳ vọng theo đề | Giá trị quan sát | Kết luận |
|---|---|---|---|
| Thông báo → lệnh | BT-22 → PM-22 | Điền bằng chứng | Khớp/không khớp |
| Lệnh → thiết bị | PM-22 → EQ-01 | Điền bằng chứng | Khớp/không khớp |
| Thiết bị → vị trí | EQ-01 tại FL-01 | Điền bằng chứng | Khớp/không khớp |
| Nơi nhận được duyệt | CC-01 | Tham chiếu phê duyệt | Có/thiếu |
| Nơi nhận trong rule áp dụng | CC-01 | Dòng rule thực tế | Khớp/không khớp |
| Nơi nhận trên chứng từ quyết toán | CC-01 | Dòng chứng từ thực tế | Khớp/không khớp |

Đừng bỏ qua dòng cuối: rule đúng ở thời điểm chụp màn hình chưa chứng minh chứng từ trước đó đã dùng cùng rule.

### 4.2. Phân biệt nơi nhận với nơi cung cấp công

Cần tách ít nhất hai vai trò trong hồ sơ:

- **CC-01 nhận chi phí bảo trì của bài thử.**
- **Trung tâm chi phí cung cấp công nội bộ**, nếu hệ thống thể hiện, là nguồn phân bổ hoạt động cho 1,5 giờ công.

Hai vai trò có thể trùng hoặc khác nhau tùy dữ liệu thật. Đề không cho mã trung tâm cung cấp công, vì vậy không được tự đồng nhất nó với CC-01.

Nếu chỉ thấy một cost center trên màn hình rồi suy ra đó là settlement receiver, người kiểm tra có thể đã nhìn nhầm trường. Hãy ghi cả tên trường, vai trò và đối tượng chứa trường đó, thay vì chỉ ghi mã.

### 4.3. Không mặc định rule tự sinh là đúng

Một rule được hệ thống đề xuất vẫn phải đối chiếu với CC-01. SAP có cơ chế tạo rule mặc định dựa trên account assignment và cho phép bảo trì rule với tham số khác; tỷ lệ, số tương đương hoặc số tiền có thể được dùng tùy cấu hình. Xem [SAP Help: Working with Settlement Rules](https://help.sap.com/docs/PRODUCT_ID/2dfa044a255f49e89a3050daf3c61c11/b06e157741264b35b6c301b00f0e85ce.html).

Ví dụ kiểm tra do bài này đề xuất: nếu dữ liệu chủ đang dẫn đến một receiver khác CC-01, ghi nhận sự khác biệt và xin xác nhận dữ liệu/quy tắc cần sửa trong hệ thống thử. Không sửa hàng loạt thiết bị chỉ để làm cho một phép thử đạt.

## 5. Phiếu kiểm tra distribution rule của PM-22

### 5.1. Nội dung cần chụp hoặc xuất

Trên đúng PM-22, thu thập:

1. Loại receiver và mã receiver của từng dòng liên quan.
2. Phần chia chi phí: theo phần trăm, số tương đương hay số tiền.
3. Loại quyết toán của dòng.
4. Hiệu lực kỳ/năm và ledger nếu hệ thống dùng.
5. Tham số chạy thực tế để xác định dòng nào được chọn.
6. Lịch sử quyết toán đã có, gồm chứng từ đảo nếu có.

SAP công bố thuộc tính tỷ lệ và giới hạn hiệu lực của rule trong tài liệu [Maintenance Order Settlement Rule (Version 2)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9a02a02d849d4b38a7320d94a71d2a22/59ae5b7d2177445e9b3ac208111d238a.html?locale=en-US&state=PRODUCTION&version=2023.latest). Trong hồ sơ bài thử, các thuộc tính này phải được đọc từ rule thực tế, không suy từ ngày tạo lệnh.

### 5.2. Quy tắc kỳ vọng của bài thử

Về nghiệp vụ, toàn bộ chi phí hợp lệ của PM-22 phải về CC-01. Nếu hệ thống thử sử dụng tỷ lệ, mong đợi **100% đến CC-01 trong tập dòng có hiệu lực được chọn cho lần chạy tương ứng**.

Không cộng cơ học phần trăm của mọi dòng trong màn hình. Hai dòng cùng receiver nhưng thuộc hai loại quyết toán khác nhau không mặc nhiên là chuyển 200%.

SAP phân biệt:

- **PER:** xét chi phí trong kỳ quyết toán liên quan.
- **FUL:** xét chi phí phát sinh đến phạm vi quyết toán đầy đủ.

Việc có thêm dòng FUL phụ thuộc cấu hình và cách tạo rule; không biến hướng dẫn của một phiên bản thành thao tác áp dụng mọi hệ thống. Xem [SAP Help: Working with Settlement Rules](https://help.sap.com/docs/PRODUCT_ID/2dfa044a255f49e89a3050daf3c61c11/b06e157741264b35b6c301b00f0e85ce.html).

Với bài thử tháng 06/2026, phải xác nhận kỳ tài chính tương ứng. Chỉ dùng kỳ 06/năm tài chính 2026 nếu hệ thống đào tạo dùng năm tài chính theo năm dương lịch. Nếu không, điền kỳ quy đổi thực tế và giải thích rõ.

### 5.3. Những sai khác phải dừng trước khi ghi sổ

- Receiver áp dụng không phải CC-01.
- Quy tắc còn 80% tới CC-01 nhưng không có căn cứ phân bổ 20% còn lại.
- Rule đúng CC-01 nhưng chưa có hiệu lực trong kỳ đang chọn.
- Chọn nhầm lệnh, năm tài chính, loại tiền hoặc phạm vi ledger.
- Chưa giải thích được một khoản chi phí nguồn hoặc lịch sử quyết toán cũ.
- Nhật ký test run có lỗi chưa được xử lý.

Việc phần mềm cho phép lưu một rule không thay thế việc kiểm tra yêu cầu nghiệp vụ của bài này.

## 6. Tự dựng bảng chi phí nguồn trước khi chạy quyết toán

Không mở đầu bằng “hệ thống phải hiện 700.000”. Hãy tự tính từng thành phần, rồi mới dùng tổng làm mốc đối chiếu.

### 6.1. Phụ tùng: lượng xuất ròng mới là cơ sở

```text
Giá trị xuất      = 2 × 150.000 = 300.000
Giá trị trả lại   = 1 × 150.000 = 150.000
Chi phí vật tư ròng             = 150.000 đồng
```

Cần xem chứng từ trả có tham chiếu về đúng PM-22 hay không. Trả một chiếc vào kho nhưng không ghi giảm đúng đối tượng chi phí không đủ để kết luận PM-22 còn 150.000.

Dự trữ hai chiếc là kế hoạch nhu cầu, không phải một khoản 300.000 để cộng thêm vào chi phí xuất. Một bảng có cả “dự trữ 300.000” và “xuất 300.000” rồi cộng hai dòng là sai cơ sở tính.

### 6.2. Công nội bộ: 1,5 giờ, không phải một giờ dừng máy

```text
Chi phí công = 1,5 × 200.000 = 300.000 đồng
```

Trong 1,5 giờ đã có 30 phút chuẩn bị ngoài khoảng dừng máy. Không loại 30 phút đó khỏi chi phí chỉ vì máy dừng một giờ. Cũng không cộng thêm 30 phút một lần nữa vào 1,5 giờ.

Ở bảng đối chiếu, tách hai chỉ tiêu:

| Chỉ tiêu | Giá trị của đề | Vai trò |
|---|---:|---|
| Khoảng dừng được duyệt | 12:00–13:00 | Ràng buộc lịch bảo trì |
| Công nội bộ ghi nhận | 1,5 giờ | Cơ sở tính 300.000 đồng công |

Khoảng dừng được duyệt không tự chứng minh thời gian dừng thực tế. Bài này không có số liệu thực đo để kết luận về downtime thực tế.

### 6.3. Dịch vụ và hóa đơn: một dịch vụ, một chi phí

Dịch vụ ngoài của PM-22 là 250.000 đồng. Đề xác định nó được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ.

Nếu bút toán nghiệm thu đã ghi 250.000 vào PM-22, hóa đơn khớp phải được truy với bút toán đó. Không thêm một khoản 250.000 nữa chỉ vì có thêm một chứng từ trong document flow. Số lượng chứng từ không phải số lần phát sinh chi phí.

Phép kiểm tra tối thiểu cho nhánh “đã ghi khi nghiệm thu”:

```text
Chi phí dịch vụ trên lệnh trước hóa đơn khớp = 250.000
Chi phí dịch vụ trên lệnh sau hóa đơn khớp   = 250.000
Mức tăng chi phí do hóa đơn khớp             =       0
```

Nếu báo cáo tăng thêm, phải truy bản chất bút toán, dòng tài khoản và tham chiếu. Không kết luận mọi hóa đơn luôn bằng 0 chi phí: hóa đơn chênh lệch, cách định giá hay thời điểm ghi nhận khác là tình huống khác, không nằm trong bộ dữ kiện này.

### 6.4. Bảng cầu nối chuẩn

| Nguồn | Tăng chi phí | Giảm chi phí | Chi phí ròng |
|---|---:|---:|---:|
| Xuất phụ tùng | 300.000 | 0 | 300.000 |
| Trả phụ tùng | 0 | 150.000 | -150.000 |
| Công nội bộ | 300.000 | 0 | 300.000 |
| Dịch vụ ngoài | 250.000 | 0 | 250.000 |
| **Cộng** | **850.000** | **150.000** | **700.000** |

Các cột tăng/giảm ở đây là quy ước đọc bảng bài tập, không phải khẳng định mọi báo cáo SAP dùng cùng dấu hay cùng cột.

## 7. Thiết kế lượt quyết toán có kiểm soát

### 7.1. Chuẩn bị phạm vi quan sát

Trước lượt thử, ghi vào biên bản:

```text
Sender:                       PM-22
Technical object:             EQ-01 tại FL-01
Approved receiver:            CC-01
Currency used for comparison: VND
Posting cut-off:               [điền thời điểm chốt chứng từ]
Settlement period/year:        [điền theo fiscal year variant]
Ledger scope, if applicable:   [điền]
Prior settlement/reversal:     [điền; không mặc định bằng 0]
```

Chi phí nguồn và chi phí nhận phải được so trong cùng loại tiền và phạm vi. Không lấy số tiền ở currency này so trực tiếp với số ở currency khác.

Với hệ thống có nhiều ledger, phải xác định phạm vi cần hoàn tất. SAP nêu việc quyết toán đầy đủ có thể phải xét tất cả ledger liên quan, và điều kiện đóng lệnh phụ thuộc settlement profile. Xem [SAP Learning: Period-End Closing Maintenance Orders (BF7)](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-asset-management/explaining-period-end-closing-maintenance-orders-bf7-_ffb678d5-4ed4-49fe-aac1-2fd5ac6fc4c5).

### 7.2. Chạy thử trước, không lấy log mô phỏng làm bằng chứng ghi sổ

Chọn chức năng quyết toán được hỗ trợ trên phiên bản hệ thống đào tạo. Tài liệu SAP mô tả app **Run Settlement - Actual (F4568)** cho việc thử hoặc thực hiện quyết toán đối tượng đơn và xem chi tiết sender/receiver. Khả dụng phải được đối chiếu với release và quyền của môi trường. Xem [SAP Help: Run Settlement - Actual](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/65511a912abd45518fdab7d995304e47.html?locale=en-US&source=productlink-webassistant).

Trình tự đề nghị cho PM-22:

1. Chụp trạng thái trước: chi phí ròng, khoản đã quyết toán, số dư, rule áp dụng.
2. Thực hiện test run/mô phỏng nếu chức năng đang dùng hỗ trợ.
3. Đọc chi tiết: sender phải là PM-22, receiver phải là CC-01; số tính ra phải giải thích được.
4. Nếu có lỗi, lưu thông báo và xử lý nguyên nhân trong phạm vi bài thử.
5. Chỉ chạy ghi sổ khi đúng môi trường và đã được phép thực hiện.
6. Lưu mã chứng từ thật do hệ thống sinh và đọc lại báo cáo sau chạy.

Test run có thể cho thấy dự kiến chuyển 700.000, nhưng chưa đủ chứng minh CC-01 đã nhận 700.000. Bằng chứng thực tế cần lấy sau lượt ghi sổ.

### 7.3. Đọc kết quả theo ba vế

Cho nhánh đơn giản: chưa có quyết toán trước đó, không có số dư đầu kỳ hay điều chỉnh ngoài đề, đầy đủ mọi chi phí đã ghi nhận trước lần chạy:

```text
Chi phí ròng PM-22                    700.000
Credit quyết toán khỏi PM-22          700.000
Debit quyết toán nhận tại CC-01       700.000
Số dư PM-22 sau quyết toán                  0
```

Ba phép kiểm tra:

- **Nguồn:** 700.000 được giải thích bằng vật tư, công và dịch vụ.
- **Luồng chuyển:** 700.000 từ PM-22 đi đúng CC-01.
- **Phần còn lại:** 700.000 - 700.000 = 0 trên lệnh trong phạm vi đã chọn.

Không chỉ chụp màn hình “success”. Lượt chạy không có lỗi vẫn có thể dùng nhầm receiver hoặc nhầm kỳ.

## 8. Đọc đúng báo cáo CC-01 và lịch sử PM-22

### 8.1. Số dư lệnh bằng 0 không có nghĩa chi phí gốc biến mất

Trong đối chiếu của bài tập, giữ riêng:

- Chi phí nguồn ròng: 700.000.
- Khoản quyết toán ghi giảm: 700.000.
- Số dư chưa chuyển: 0.

Lịch sử vật tư, công và dịch vụ vẫn cần để giải thích 700.000. Nếu chỉ xem một chỉ tiêu ròng sau quyết toán rồi báo “lệnh không phát sinh chi phí”, người kiểm tra đã nhầm số dư với mức tiêu dùng nguồn lực.

### 8.2. Không đòi tổng báo cáo CC-01 phải đúng 700.000

CC-01 có thể còn chi phí từ những công việc khác, số dư trước đó hoặc dòng credit phân bổ công. Đề không đưa toàn bộ sổ CC-01.

Điều phải chứng minh là **khoản debit nhận do quyết toán từ PM-22**, hoặc mức thay đổi được cô lập đúng theo chứng từ và phạm vi, bằng 700.000. Không dùng tổng cộng mọi dòng CC-01 làm bằng chứng duy nhất.

Nếu trung tâm cung cấp công cũng là CC-01, credit cung cấp công 300.000 có thể cùng xuất hiện trong phạm vi báo cáo rộng. Không lấy tổng ròng của cả cung cấp công lẫn nhận quyết toán để phủ nhận khoản nhận 700.000; phải tách các luồng.

### 8.3. Không yêu cầu mọi nhóm chi phí giữ nguyên dòng tài khoản

Bảng cầu nối nghiệp vụ cần giữ 150.000 vật tư, 300.000 công và 250.000 dịch vụ. Tuy nhiên, cách hiện tài khoản tại receiver phải căn cứ allocation structure đang dùng, không áp một mẫu số dòng cố định. SAP mô tả khả năng quyết toán theo cost element hoặc dùng settlement cost element trong [G/L Accounts and Cost Elements for Settlement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6bcb3e6679b4a31a9441939ec9430db/62a1c6535e601e4be10000000a174cb4.html).

Vì vậy, nếu CC-01 thể hiện khoản tổng hợp, hãy nối nó với chứng từ quyết toán và bảng chi phí nguồn. Không tự tách bút toán receiver chỉ để báo cáo trông giống bảng bài tập.

## 9. Nhánh thử độc lập: quyết toán trước khi dịch vụ được ghi nhận

Đây là nhánh bổ sung để kiểm tra xử lý chi phí đến muộn, không cộng thêm vào nhánh quyết toán một lần ở phần 7. Mỗi nhánh cần trạng thái khởi đầu riêng, hoặc lịch sử được ghi nhận rõ.

Giả sử tại lần đầu, PM-22 đã có:

- Vật tư ròng 150.000.
- Công nội bộ 300.000.
- Chưa có 250.000 dịch vụ trong chi phí thực tế.

SAP cho phép chi phí thực tế tiếp tục phát sinh sau hoàn tất kỹ thuật và có thể quyết toán tiếp; hoàn tất kỹ thuật không tự tạo dòng chuyển chi phí. Xem [SAP Learning: Settlement](https://learning.sap.com/courses/customizing-in-sap-s-4hana-asset-management/settlement_c40717b8-4eb7-4b1d-a659-e1512361b1ca).

Bảng kỳ vọng của nhánh thử:

| Mốc kiểm tra | Chi phí nguồn lũy kế | Đã quyết toán lũy kế | Số dư lệnh |
|---|---:|---:|---:|
| Trước lần đầu | 450.000 | 0 | 450.000 |
| Sau lần đầu | 450.000 | 450.000 | 0 |
| Sau khi ghi dịch vụ, trước lần tiếp | 700.000 | 450.000 | 250.000 |
| Sau lần tiếp hoàn tất | 700.000 | 700.000 | 0 |

Khoản chuyển thêm ở lần tiếp là **250.000**, không phải cộng thêm 700.000 vào 450.000 đã chuyển.

Nếu hai lần thuộc kỳ khác nhau, phải kiểm tra lại loại quyết toán, hiệu lực rule và kỳ/năm thực tế. Không đổi ngày chứng từ để ép số liệu vào kỳ cũ chỉ nhằm khớp bảng.

Một lần chạy lặp không có chứng từ nguồn mới, không có điều chỉnh hay đảo, không được làm tổng chi phí nhận tăng thêm thành 1.400.000. Cách hệ thống trình bày lượt chạy không phát sinh có thể khác nhau; tiêu chí là không nhân đôi chi phí và giải thích được lịch sử.

## 10. Bài tập thực hành

Dừng trước phần tự đối chiếu. Dùng dữ kiện ở phần 2, tự lập câu trả lời và bằng chứng.

### Bài A — Kiểm tra một lần quyết toán đầy đủ

Trong bản sao thử, mọi chứng từ nguồn của PM-22 đã được ghi nhận và chưa có quyết toán trước.

1. Tính chi phí vật tư ròng, công, dịch vụ và tổng.
2. Nêu các trường của rule cần kiểm tra để biết CC-01 được nhận toàn bộ.
3. Chỉ ra vì sao không thể chứng minh receiver chỉ bằng trường cost center trên dữ liệu chủ thiết bị.
4. Lập bảng trước/sau cho PM-22 và khoản nhận tại CC-01.
5. Nêu những gì cần lấy sau ghi sổ mà test run chưa cung cấp.

### Bài B — Tìm lỗi trong hồ sơ kế toán

Xét từng lỗi **độc lập**, khôi phục dữ liệu đúng trước bài kế tiếp:

- Bỏ sót chứng từ trả một phụ tùng.
- Chỉ tính một giờ công vì lịch dừng máy dài một giờ.
- Cộng thêm 30 phút chuẩn bị vào 1,5 giờ đã cho.
- Chi phí dịch vụ đã có 250.000 khi nghiệm thu, nhưng hóa đơn khớp làm tăng thêm 250.000.
- Chuyển đủ tổng đúng nhưng receiver thực tế không phải CC-01.
- Màn hình tổng CC-01 có số khác 700.000, chưa lọc được chứng từ từ PM-22.

Với mỗi lỗi, xác định: số tiền lệch dự kiến nếu tính được, bằng chứng cần truy, và vì sao không được sửa rule để che lỗi nguồn.

### Bài C — Dịch vụ đến sau hoàn tất kỹ thuật

Lần đầu chỉ có vật tư và công. Dịch vụ 250.000 được ghi sau đó, vẫn trước đóng nghiệp vụ.

1. Tính số tiền chuyển lần đầu, phần còn lại sau ghi dịch vụ và số chuyển thêm.
2. Thiết kế phép thử chạy lại mà không có chi phí mới.
3. Giải thích vì sao không thể dùng ảnh số dư 0 ở lần đầu để kết luận toàn bộ PM-22 đã kết thúc về tài chính.

### Hồ sơ cần nộp

- Một bảng chi phí nguồn có tham chiếu chứng từ.
- Một phiếu kiểm tra rule và thông số chạy.
- Một bảng đối chiếu sender/receiver/số dư.
- Nhật ký test run và kết quả sau ghi sổ, nếu đã thực hành trên sandbox được phép.
- Danh sách điểm chưa chứng minh được; không điền kết quả “PASS” cho dữ kiện chưa quan sát.

## 11. Tự đối chiếu và giải thích

### 11.1. Kết quả bài A

```text
Vật tư       = (2 - 1) × 150.000 = 150.000
Công         = 1,5 × 200.000     = 300.000
Dịch vụ      =                     250.000
Tổng         =                     700.000
```

Rule áp dụng phải đưa toàn bộ chi phí hợp lệ đến CC-01 theo kỳ, năm và phạm vi thực tế. Sau quyết toán đầy đủ trong nhánh không có lịch sử trước: PM-22 được credit 700.000, CC-01 nhận debit quyết toán 700.000, số dư PM-22 bằng 0.

Đây là đáp án của mô hình dữ liệu bài tập, không phải số chứng từ hoặc kết quả chạy thật.

### 11.2. Kết quả bài B

| Lỗi độc lập | Tổng sai dự kiến | Lệch so với 700.000 | Hướng kiểm tra |
|---|---:|---:|---|
| Không ghi giảm một phụ tùng trả | 850.000 | +150.000 | Chứng từ trả và account assignment |
| Chỉ tính một giờ công | 600.000 | -100.000 | Xác nhận đủ 1,5 giờ |
| Tính thêm 0,5 giờ vào 1,5 giờ | 800.000 | +100.000 | Xác định thời gian chuẩn bị đã nằm trong tổng |
| Ghi dịch vụ hai lần | 950.000 | +250.000 | Nối nghiệm thu, hóa đơn và chi phí trên lệnh |
| Đúng tổng nhưng sai receiver | Có thể vẫn 700.000 | Không nhất thiết lệch tổng | Sai nơi nhận vẫn là FAIL |
| Tổng CC-01 khác 700.000 | Chưa thể tính | Chưa thể kết luận | Cô lập khoản nhận từ PM-22 |

Không cộng các độ lệch ở những dòng này. Chúng là các bản sao thử riêng.

### 11.3. Kết quả bài C

Lần đầu chuyển 450.000. Sau ghi dịch vụ, chi phí nguồn lũy kế là 700.000, phần chưa chuyển là 250.000. Lần sau chuyển phần bổ sung 250.000; tổng về CC-01 đạt 700.000.

Ảnh số dư 0 ở lần đầu chỉ chứng minh trạng thái tại thời điểm chụp và trong phạm vi đang xem. Nó không chứng minh chứng từ dịch vụ chưa đến đã được xử lý.

## 12. Ma trận nghiệm thu cho PM-22

| Mã kiểm tra | Điều kiện/biến thể | Tiêu chí đạt |
|---|---|---|
| ST-01 | Dữ liệu đầy đủ, chưa quyết toán | Nguồn giải thích được 700.000 |
| ST-02 | Rule áp dụng | Toàn bộ chi phí hợp lệ về CC-01 |
| ST-03 | Sau lượt ghi sổ đầy đủ | Credit sender = debit receiver = 700.000 trong phạm vi so sánh |
| ST-04 | Số dư sau quyết toán | 0, có lịch sử giải thích đầy đủ |
| ST-05 | Chứng từ trả phụ tùng | Giảm đúng PM-22 150.000 |
| ST-06 | Công chuẩn bị | Không thiếu hoặc nhân đôi 0,5 giờ |
| ST-07 | Hóa đơn khớp sau nghiệm thu đã ghi chi phí | Không cộng thêm 250.000 vào chi phí |
| ST-08 | Dịch vụ ghi sau lần quyết toán đầu | Chuyển thêm 250.000, tổng lũy kế 700.000 |
| ST-09 | Chạy lại, không có thay đổi nguồn | Không nhân đôi khoản nhận |
| ST-10 | Đổi receiver sai trong bản sao | Người kiểm tra phát hiện FAIL dù số dư lệnh có thể về 0 |
| ST-11 | Sai hiệu lực/kỳ | Không chấp nhận kết quả nếu chưa giải thích rule áp dụng |
| ST-12 | Chỉ có test run | Chưa kết luận đã ghi sổ |
| ST-13 | Báo cáo CC-01 chứa nhiều luồng | Cô lập được khoản nhận do PM-22 |

Mã ST chỉ là nhãn ca kiểm tra trong bài học, không phải mã thông báo SAP.

## 13. Cách xử lý chênh lệch mà không che lỗi

Nếu số quyết toán không đúng, đi theo thứ tự:

1. **Kiểm tra phạm vi:** đúng lệnh, kỳ, năm, ledger, currency và thời điểm chốt chưa?
2. **Kiểm tra nguồn:** có thiếu trả vật tư, thiếu công hoặc thiếu dịch vụ không?
3. **Kiểm tra trùng:** hóa đơn và nghiệm thu có bị cộng hai lần không?
4. **Kiểm tra lịch sử:** trước đó đã chuyển hoặc đảo bao nhiêu?
5. **Kiểm tra rule:** đúng receiver và dòng có hiệu lực chưa?
6. **Kiểm tra ánh xạ:** có khoản nguồn chưa giải thích được trên chứng từ quyết toán không?
7. **Kiểm tra receiver:** khoản nhận đã được cô lập đúng hay đang xem tổng cost center?

Không sửa tỷ lệ từ 100% xuống một số khác chỉ để chuyển ra đúng 700.000 khi nguồn đang bị ghi trùng 950.000. Cách đó có thể làm số nhận trông đúng nhưng giữ lại chi phí sai trên lệnh.

Nếu chuyển sai nơi nhận, lưu bằng chứng trước sửa và xác định phương án đảo/điều chỉnh theo chức năng của release cùng quyền được cấp. Không ghi một bút toán thủ công bù cho đủ rồi bỏ qua lịch sử cũ.

Không đóng nghiệp vụ chỉ vì công việc kỹ thuật đã hoàn tất. Trong bài thử, vẫn phải xử lý dịch vụ đến sau và chứng minh hoàn tất quyết toán theo cấu hình. SAP mô tả điều kiện đóng phụ thuộc profile và phạm vi ledger trong [Period-End Closing Maintenance Orders (BF7)](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-asset-management/explaining-period-end-closing-maintenance-orders-bf7-_ffb678d5-4ed4-49fe-aac1-2fd5ac6fc4c5).

## 14. Kết luận

Một hồ sơ đạt phải nối được **BT-22 → PM-22 → EQ-01/FL-01 → rule áp dụng → chứng từ quyết toán → khoản nhận CC-01**.

Mốc kiểm tra của nhánh bảo trì là:

> Vật tư ròng 150.000 + công 300.000 + dịch vụ 250.000 = 700.000 đồng chuyển về CC-01.

Nhưng con số đúng chỉ có ý nghĩa khi đúng nguồn, đúng nơi nhận, đúng phạm vi và không bị nhân đôi. Số dư bằng 0 là một vế của bằng chứng, không phải toàn bộ kết luận.
