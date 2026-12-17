# Thực hiện một lệnh sản xuất và đối chiếu vật tư, sản lượng cùng chi phí

Một lệnh sản xuất chỉ được nghiệm thu khi ba bộ số liệu giải thích được cho nhau: vật tư đã tiêu hao, sản phẩm thực sự tạo ra và chi phí đã ghi nhận. Trạng thái hoàn tất trên lệnh không thay thế được việc đối chiếu này.

Bài thực hành thuộc phạm vi SAP Functional, nối nghiệp vụ PP với tồn kho MM và theo dõi chi phí CO/FI. Bạn sẽ thực hiện tình huống MO-06 tại nhà máy NM01, giữ bằng chứng theo từng mốc, rồi chứng minh vì sao số lượng thành phẩm nhập kho không bằng số lượng lệnh ban đầu và vì sao giá trị nhập kho không bằng toàn bộ chi phí thực tế.

## 1. Kết quả cần đạt và giới hạn thực hành

Sau bài này, bạn có thể:

- Kiểm tra dữ liệu chủ và phiên bản BOM thực sự được dùng trong lệnh.
- Phân biệt cấp vật tư, xác nhận công đoạn, nhập thành phẩm và xuất giao khách.
- Theo dõi hàng đạt, hàng chờ làm lại và hàng loại mà không đếm trùng sản lượng.
- Đối chiếu một xác nhận MES đến muộn và đến lặp với chứng từ đã hạch toán.
- Giải thích chi phí thực tế, giá nhập tiêu chuẩn và chênh lệch trước quyết toán.
- Lập hồ sơ kiểm thử có thể truy ngược từ bảng tổng hợp về từng chứng từ nguồn.

Chỉ thao tác trong client hoặc tenant huấn luyện đã được cho phép. Không dùng ngày hạch toán, tài khoản, kho hoặc lệnh sản xuất thật để mô phỏng tình huống này. Các thao tác sau đây là hướng dẫn cho người học, không phải xác nhận rằng bài đã được chạy trên SAP.

Đây là nhánh lắp ráp của bộ dữ liệu NM-06, tháng 06/2026, giờ Việt Nam. Không đưa chi phí lệnh bảo trì PM-22, mẻ phối trộn ME-20 hay sản xuất theo đơn SO-M6 vào MO-06. Bỏ qua thuế, không có giao dịch khác ngoài những giao dịch được nêu.

### Phạm vi hệ thống

Lấy luồng production order trên SAP S/4HANA làm khung tham chiếu. SAP GUI ở hệ thống hỗ trợ có thể dùng CO01/CO02/CO03 để tạo, sửa và xem lệnh; CO11N để xác nhận công đoạn. Fiori, quyền vai trò và cách bố trí màn hình phụ thuộc phiên bản triển khai. Ghi rõ phiên bản, ứng dụng và đường đi bạn thực sự dùng thay vì ghi rằng mọi hệ thống đều có cùng màn hình. Các mã giao dịch tham khảo được SAP liệt kê tại [Transaction codes and Tables](https://help.sap.com/docs/support_content/sapo/3354621462.html).

Bài dùng phương án minh bạch: xuất vật tư và nhập thành phẩm được kiểm soát riêng, đối chiếu được với xác nhận. Nếu sandbox sử dụng backflush hoặc nhập tự động, phải lập bảng ánh xạ sự kiện trước khi chạy; không làm thêm giao dịch thủ công cho cùng nghiệp vụ.

## 2. Đề bài: dữ liệu đầu vào

Phần 2 đến phần 9 là đề và quy trình thực hiện. Phần 10 trở đi là phần tự đối chiếu; nên hoàn thành bảng làm việc trước khi đọc kết quả.

### 2.1. Lệnh và vật tư

| Thuộc tính | Dữ liệu thực hành |
|---|---|
| Nhà máy | NM01 |
| Lệnh chính | MO-06, phát hành ngày 14/06/2026 |
| Thành phẩm | Bộ V6 |
| Số lượng kế hoạch | 100 bộ |
| BOM B1 | Có hiệu lực đến hết 14/06; mỗi bộ cần 1 thân và 2 vòng G1 |
| BOM B2 | Từ 15/06; thay 2 vòng G1 bằng 2 vòng G2, áp dụng cho lệnh mới |
| Ngoại lệ được duyệt | EC-06 ký 13/06, MO-06 tiếp tục giữ B1 |
| Giá thân | 50.000 đồng/chiếc |
| Giá vòng G1 | 5.000 đồng/chiếc |
| Dự trữ đầu kỳ dùng cho MO-06 | 105 thân và 220 vòng G1 |
| Giá nhập tiêu chuẩn V6 | 75.000 đồng/bộ |

B1 và B2 là tên quy ước của hai cấu hình BOM trong bài. Khi vào SAP, ghi lại BOM alternative, production version và ngày lựa chọn dữ liệu chủ tương ứng. Không tự suy rằng tên B1 chính là một mã trường chuẩn của SAP.

Lệnh đối chứng MO-07 được phát hành ngày 15/06 cho 10 bộ mới, dùng B2 và cần 10 thân, 20 vòng G2. Chỉ dùng MO-07 để kiểm tra phiên bản trên bản sao kiểm thử; không cấp phát từ kho của MO-06.

### 2.2. Diễn biến nghiệp vụ

| Ngày | Sự kiện phải tái hiện |
|---|---|
| 14/06 | Cấp 100 thân và 200 vòng G1, vòng thuộc lô G-14. Ghi nhận 1.000.000 đồng nhân công và 500.000 đồng chi phí chung. |
| 15/06 | Cả 100 bộ đã qua công đoạn lắp ráp: 90 bộ đạt, 6 bộ chờ làm lại, 4 bộ loại. Chưa nhập thành phẩm ở mốc này. |
| 16/06 | Cấp thêm 6 vòng G1 thuộc lô G-16, mỗi bộ làm lại thay 1 vòng. Ghi nhận 120.000 đồng nhân công làm lại. |
| 17/06 | Tái kiểm 6 bộ: 5 đạt, 1 loại. Nhập kho toàn bộ sản phẩm đạt. Xuất 30 bộ từ nhóm đạt lần đầu cho KH-06 theo PX-06. |

Dữ liệu tích hợp cho ngày 16/06:

- MES ghi xác nhận làm lại CF-16 lúc 14:00.
- ERP nhận CF-16 lúc 14:20 và nhận lại cùng sự kiện lúc 14:25.
- Phiếu cấp 6 vòng đã được ghi riêng và phải đối chiếu bằng tham chiếu.
- CF-16 mô tả 6 bộ đã làm lại và 120.000 đồng công; 6 bộ vẫn chờ tái kiểm đến 17/06.
- Không được xuất tiếp 6 vòng hoặc ghi thêm một lần chi phí công khi tiếp nhận lại sự kiện.

Tại mốc 15/06, bài dùng giả định kiểm thử: chỉ định giá 6 bộ đang làm lại theo vật tư đã cấp, đơn giá 60.000 đồng/bộ. Theo dõi riêng 90 bộ hoàn tất đang chờ nhập. Giả định này không phải phương pháp tính WIP mặc định của SAP.

### 2.3. Nhiệm vụ phải nộp

1. Bằng chứng MO-06 dùng B1 sau ngày 15/06 và MO-07 dùng B2.
2. Sổ vật tư đầu kỳ, cấp phát, tồn cuối; tách lô G-14 và G-16.
3. Bảng trạng thái sản phẩm tại 15/06 và cuối 17/06.
4. Nhật ký xử lý CF-16, chứng minh lần nhận lặp không tạo tác động mới.
5. Bảng chi phí thực tế, giá trị nhập thành phẩm, chênh lệch và xuất bán theo giá chuẩn.
6. Kết quả quyết toán thử theo đối tượng nhận chênh lệch đã được duyệt.
7. Danh sách chứng từ và một kết luận đạt hoặc không đạt có lý do.

Không dùng ảnh chụp một màn hình tổng tiền làm toàn bộ bằng chứng.

## 3. Chuẩn bị và chốt thiết kế kiểm thử

### 3.1. Vai trò và dữ liệu cần sẵn có

| Nhóm | Điều kiện cần kiểm tra trước khi tạo lệnh |
|---|---|
| PP | V6 có dữ liệu sản xuất, BOM, routing và production version phù hợp với sandbox. |
| MM | Thân, G1, G2 có đơn vị tính rõ ràng; kiểm tra nhà máy, kho và batch management nếu dùng lô SAP. |
| CO | Work center, cost center, activity type và cách ghi nhận chi phí đã được chuẩn bị; có thể truy chi phí về MO-06. |
| FI/CO | Kỳ 06/2026 được phép dùng trong sandbox; giá chuẩn và account determination đã được người phụ trách xác nhận. |
| Chất lượng | Có cách lưu quyết định đạt, làm lại và loại; nếu chưa cấu hình QM thì dùng hồ sơ kiểm tra được giảng viên duyệt. |
| Tích hợp | Có nhật ký hoặc bảng kiểm thử để lưu mã CF-16, thời điểm nhận và tác động đã hạch toán. |

Đề không cung cấp giá giờ công, activity quantity, cost element hay tài khoản G/L cụ thể. Không tự chọn số giờ và mức giá bất kỳ rồi tuyên bố đó là dữ liệu NM-06. Nếu xác nhận trong sandbox tính chi phí theo giờ, người phụ trách phải chuẩn bị cặp lượng và đơn giá cho ra đúng các số tiền đề bài; ghi rõ đó là cấu hình bổ sung của môi trường.

Tương tự, 500.000 đồng chi phí chung phải có nguồn hạch toán xác định. Nếu tính bằng overhead costing, không ghi thêm một bút toán thủ công 500.000 đồng nữa. Nếu dùng bút toán mẫu đã duyệt để mô phỏng, phải tắt hoặc loại trừ lần tính tự động tương ứng trên dữ liệu thử.

### 3.2. Chọn một cơ chế cho mỗi tác động

Trước khi thao tác, điền bảng sau bằng cấu hình thực tế:

| Tác động | Cơ chế đã chọn | Chứng từ hoặc log kiểm chứng |
|---|---|---|
| Xuất 100 thân và 200 vòng | Thủ công theo lệnh hoặc backflush, chọn một | Material document và dòng lệnh liên quan |
| Xuất thêm 6 vòng | Phiếu cấp riêng ngày 16/06 | Material document tham chiếu CF-16 |
| Ghi 1.000.000 đồng công | Xác nhận hoặc nguồn được duyệt, không cộng cả hai | Confirmation và dòng chi phí |
| Ghi 120.000 đồng công làm lại | Một sự kiện nghiệp vụ CF-16 | Log tiếp nhận và dòng chi phí |
| Nhập thành phẩm | Nhập riêng ngày 17/06 trong phương án chuẩn của bài | Material document theo MO-06 |
| Chi phí chung | Một nguồn 500.000 đồng | Chứng từ hoặc kết quả overhead |

SAP có thể tạo goods issue qua backflush và goods receipt tự động khi xác nhận, tùy chỉ báo của component, control key và production scheduling profile. Vì vậy cần xem trước các goods movement được đề xuất, không suy rằng confirmation chỉ ghi thời gian. Xem [Goods Movements for Confirmation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/34de0103497c4b80a7c7fbf6952ff971/1604b753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Nếu chưa kiểm soát được cơ chế tự động, dừng ở bước chuẩn bị và ghi thiếu điều kiện. Không sửa cấu hình dùng chung hoặc đóng kỳ chỉ để ép kết quả bài tập.

### 3.3. Bảng bằng chứng

Mỗi dòng nghiệp vụ nên lưu tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| Mã tình huống và lệnh SAP thực tế | Phân biệt MO-06 quy ước với số lệnh hệ thống sinh |
| Ngày chứng từ, ngày hạch toán | Tách thời điểm nghiệp vụ và kỳ kế toán |
| Mã vật tư, lô, đơn vị, số lượng | Đối chiếu lượng và nguồn cấp |
| Số chứng từ, năm, item | Tìm lại đúng dòng, kể cả khi một chứng từ có nhiều vật tư |
| Confirmation, công đoạn, mã nguồn MES | Truy sự kiện CF-16 |
| Số tiền và đối tượng nhận chi phí | Xác định chi phí thật sự vào lệnh nào |
| Tham chiếu đảo hoặc xử lý lặp | Chứng minh đã sửa lỗi, không chỉ che lỗi trên báo cáo |

Nếu hệ thống tự cấp số lệnh, giữ bảng ánh xạ MO-06 → số SAP thay vì cố ép number range hoặc dùng lại lệnh của người khác.

## 4. Tạo, kiểm tra và phát hành MO-06

1. Vào chức năng tạo production order của sandbox, chọn V6 và nhà máy NM01 đã ánh xạ.
2. Nhập số lượng 100 bộ, ngày kế hoạch và ngày lựa chọn BOM phù hợp với dữ liệu 14/06/2026.
3. Kiểm tra production version, routing, đơn vị và danh sách component trước khi lưu.
4. Lưu ảnh hoặc bản xuất danh sách component gồm mã, lượng kế hoạch, kho và chỉ báo backflush.
5. Gắn tham chiếu phê duyệt EC-06 bằng phương thức được sandbox cho phép; không dùng ghi chú để thay thế cấu hình lựa chọn BOM.
6. Chạy kiểm tra sẵn sàng vật tư và lỗi master data. Chỉ phát hành khi người học giải thích được các cảnh báo còn lại.
7. Lưu số lệnh, trạng thái và thời điểm phát hành.

Không cần đổi BOM chủ sau ngày 15/06 để giữ MO-06. Cần chứng minh component của chính lệnh vẫn phù hợp với B1 và ngoại lệ EC-06. Khi master data thay đổi, lệnh đã tạo không tự động nhận mọi thay đổi mới; thao tác đọc lại master data có thể làm thay đổi dữ liệu của lệnh. Do đó không dùng Read PP Master Data một cách tùy tiện sau khi đã chốt bằng chứng B1. Cơ chế này được SAP mô tả tại [Actions: Reread master data](https://help.sap.com/docs/SUPPORT_CONTENT/prodord/3138697928.html?q=CO15).

Trên bản sao dành cho MO-07, kiểm tra lệnh mới ngày 15/06 chọn B2 với 10 thân và 20 vòng G2. Không hạch toán cấp vật tư đối chứng vào dòng tồn của MO-06. Nếu cả hai lệnh cùng dùng G1 sau khi đáng lẽ MO-07 phải chọn B2, đó là lỗi kiểm thử dữ liệu chủ, không phải lý do sửa số lượng thực tế của MO-06.

## 5. Cấp vật tư và ghi nhận mốc 15/06

### 5.1. Xuất vật tư ngày 14/06

Thực hiện goods issue có tham chiếu MO-06 hoặc reservation của lệnh:

- 100 thân.
- 200 vòng G1, lô G-14.
- Ngày hạch toán trong kỳ thực hành đã được duyệt.

Trong luồng chuẩn, goods issue cho order thường sử dụng movement type 261. Kiểm tra loại chuyển động được cấu hình trong sandbox và lưu chứng từ; đừng dùng một phiếu xuất khác đối tượng chỉ vì tồn kho cũng giảm. SAP hướng dẫn tham chiếu lệnh và các component trong [Withdrawing Material Components](https://help.sap.com/docs/SAP_ERP/bfece09273bd474d82fdd97bae070c25/c803b753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

Sau khi ghi, đối chiếu đồng thời:

- Tồn kho vật tư đã giảm đúng lượng.
- Component withdrawal của đúng lệnh được cập nhật.
- Chi phí vật tư của MO-06 tăng đúng theo đơn giá đề.
- Không còn một phiếu backflush chờ chạy sẽ ghi thêm cùng lượng.

Chỉ nhìn tồn kho là chưa đủ: xuất không tham chiếu đúng lệnh có thể làm chi phí hoặc reservation không phản ánh đúng nghiệp vụ.

### 5.2. Nhân công, chi phí chung và sản lượng

Ghi nhận 1.000.000 đồng công và 500.000 đồng chi phí chung theo thiết kế ở bước chuẩn bị. Xem line item của lệnh để xác định mỗi khoản chỉ xuất hiện một lần.

Tại 15/06, lập bảng trạng thái vật lý:

| Nhóm | Lượng theo đề | Cách trình bày |
|---|---:|---|
| Đạt lần đầu | 90 bộ | Đã hoàn tất, đang chờ nhập kho |
| Chờ làm lại | 6 bộ | Chưa phải thành phẩm đạt |
| Loại lần đầu | 4 bộ | Không nhập như hàng tốt |
| Đã qua công đoạn lắp ráp | 100 bộ | Chỉ tiêu tiến độ công đoạn |

Không dùng 100 bộ đã qua công đoạn làm số lượng nhập kho. Cũng không nhập 90 bộ ngày 15/06 nếu đang tái hiện đúng nhánh quy định nhập toàn bộ sản phẩm đạt vào ngày 17/06.

Việc nhập yield, scrap và rework vào confirmation phải phù hợp routing và quy trình rework đã chuẩn bị. Giữ riêng hai góc nhìn: lượng qua từng công đoạn và kết quả cuối của từng bộ sản phẩm. Cộng các confirmation ở nhiều công đoạn thành tổng sản lượng thành phẩm sẽ tạo số đếm sai.

### 5.3. Ảnh chụp dở dang tại 15/06

Lập bảng riêng cho 6 bộ đang làm lại, sử dụng định giá vật tư giản lược của đề. Không gộp 90 bộ hoàn tất đang chờ nhập vào 6 bộ này.

Nếu chạy báo cáo WIP trên SAP, lưu cả phương pháp và kết quả thực tế của sandbox. Không buộc báo cáo phải bằng bảng giản lược bằng cách ghi tay một khoản bù vào MO-06. WIP trong SAP còn phụ thuộc phương pháp tính, trạng thái lệnh và cấu hình kế toán chi phí.

## 6. Làm lại ngày 16/06 và xử lý CF-16

### 6.1. Cấp vật tư bổ sung

Xuất thêm đúng 6 vòng G1, lô G-16, tham chiếu MO-06. Lưu số material document, item và liên hệ với nghiệp vụ thay vòng của CF-16.

Sáu vòng cũ đã nằm trong 200 vòng G-14 xuất ban đầu. Đề không có nghiệp vụ trả lại vòng cũ vào kho khả dụng. Không tạo phiếu trả 6 vòng để làm đẹp định mức; phải theo dõi chúng là vòng tháo bỏ trong đối chiếu vật chất.

Phần làm lại vẫn theo B1 của MO-06, không tự thay bằng G2 chỉ vì lịch đã sang 16/06.

### 6.2. Xác nhận công và bảo toàn ý nghĩa sản lượng

Ghi nhận 6 bộ đã qua thao tác làm lại và 120.000 đồng công. Theo dõi 6 bộ này ở trạng thái chờ tái kiểm.

SAP hỗ trợ mô hình rework qua công đoạn bổ sung hoặc quy trình phù hợp khác; cách thực hiện tùy cấu hình. Bài không mặc định mọi confirmation rework đều làm tăng lượng thành phẩm nhập. Tham khảo [Rework](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/34de0103497c4b80a7c7fbf6952ff971/0305b753128eb44ce10000000a174cb4.html).

Trong hồ sơ, phải giải thích được rằng 6 bộ làm lại là 6 bộ đã nằm trong MO-06, không phải 6 bộ sản xuất mới ngoài kế hoạch. Chỉ có kết quả tái kiểm ngày 17/06 mới phân loại được phần nào trở thành sản phẩm đạt.

### 6.3. Kiểm thử tiếp nhận muộn và tiếp nhận lặp

| Mốc | Việc cần ghi vào log |
|---|---|
| 14:00 ngày 16/06 | Thời điểm MES ghi nhận CF-16 |
| 14:20 | ERP tiếp nhận lần đầu, tìm đối tượng lệnh và các tham chiếu đã có |
| 14:25 | ERP tiếp nhận lại cùng sự kiện, đối chiếu kết quả lần đầu |

Quy tắc của bài là một sự kiện nghiệp vụ chỉ có một tác động. Không giả định rằng ghi CF-16 vào trường tham chiếu bất kỳ sẽ khiến SAP tự chặn trùng. Cần chứng minh cơ chế chống lặp của luồng tích hợp được sandbox cung cấp, hoặc mô phỏng bằng bảng xử lý có kiểm soát.

Luồng kiểm thử:

1. Tìm khóa nguồn đủ phân biệt CF-16 của MO-06 và dấu vết xử lý trước đó.
2. Tìm phiếu cấp 6 vòng đã ghi riêng; liên kết thay vì tạo thêm goods issue.
3. Nếu chưa có chi phí công làm lại, ghi nhận đúng một lần qua cơ chế đã chọn.
4. Lưu số confirmation, chứng từ chi phí và kết quả xử lý cùng khóa nguồn.
5. Khi nhận lại lúc 14:25, trả hoặc ghi kết quả đã xử lý; kiểm tra không có chứng từ mới.
6. Nếu lần đầu chỉ thành công một phần, đối soát chứng từ trước khi chạy bù phần thiếu; không chạy lại toàn bộ thông điệp một cách mù quáng.

Không dùng thời điểm nhận 14:25 làm một sự kiện sản xuất mới. Không đổi ngày nghiệp vụ chỉ để khớp với thứ tự nhận thông điệp.

## 7. Tái kiểm, nhập thành phẩm và xuất PX-06

Ngày 17/06, tái kiểm 6 bộ: 5 đạt, 1 loại. Cập nhật hồ sơ chất lượng và bảng trạng thái trước khi nhập thành phẩm.

Thực hiện goods receipt theo MO-06 cho toàn bộ sản phẩm đạt. Luồng chuẩn tham chiếu order thường dùng movement type 101; kiểm tra material document và giá trị thực tế sau khi post. Quy trình SAP minh họa tại [Post Goods Receipt for Final Assembly Production Order](https://help.sap.com/docs/s4hana-cloud-best-practices/make-to-stock-production-discrete-manufacturing-bj5-sa/post-goods-receipt-for-final-assembly-production-order-fg130?locale=en-US&state=PRODUCTION&version=2608).

Nếu quản lý thành phẩm theo lô trong bài, dùng TP-14 cho nhóm đạt lần đầu và TP-16 cho nhóm đạt sau làm lại. Các mã lô này giúp chứng minh PX-06 lấy từ đúng nhóm, không làm thay đổi tổng lượng hay tổng giá trị của lệnh.

Đề yêu cầu xuất 30 bộ đạt lần đầu cho KH-06 theo PX-06. Nếu sandbox triển khai đầy đủ SD, dùng giao hàng và ghi nhận xuất kho theo luồng đã cấu hình; nếu chỉ có mô phỏng giá vốn, nêu rõ giới hạn và bằng chứng còn thiếu. Không dùng movement type xuất vật tư cho lệnh sản xuất để thay cho xuất giao khách.

Sau giao hàng, đối chiếu:

- Số lượng nhập từ MO-06.
- Số lượng xuất trên PX-06.
- Tồn thành phẩm còn lại, tách nhóm nếu có.
- Giá trị tồn và giá vốn theo mức nhập tiêu chuẩn.
- Số dư chi phí trên chính lệnh, trước khi thực hiện quyết toán.

Đề không cung cấp doanh thu của nhánh xuất PX-06 trong bài này. Không lấy giá bán của nhánh thu hồi độc lập để tự tính doanh thu hoặc lãi gộp.

## 8. Đối chiếu chi phí và quyết toán thử

### 8.1. Hai lớp giá trị cần tách

Chi phí thực tế là các khoản đã ghi nhận vào MO-06: vật tư, công và chi phí chung. Giá trị nhập kho là lượng sản phẩm đạt nhân với giá nhập tiêu chuẩn của tình huống.

Chênh lệch giữa hai lớp chưa được tự động cộng vào giá vốn xuất 30 bộ chỉ vì lệnh đã hoàn tất. Với vật tư định giá theo giá chuẩn, SAP có cơ chế theo dõi và xử lý chênh lệch qua quyết toán; kết quả phụ thuộc cấu hình. Xem [Goods Receipts in Cost Object Controlling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f1d0d7531a4d414de10000000a174cb4.html).

Ghi rõ báo cáo đang xem ở bước nào: trước nhập kho, sau nhập kho, trước quyết toán hay sau quyết toán. So sánh hai ảnh chụp ở hai thời điểm khác nhau mà không giải thích sẽ tạo một sai lệch giả.

### 8.2. Cách chạy phần quyết toán

1. Xác nhận đã có đủ chứng từ của nhánh chính và không còn hàng chờ tái kiểm.
2. Kiểm tra trạng thái lệnh và điều kiện kế toán chi phí theo mô hình sandbox.
3. Kiểm tra settlement rule, receiver và kỳ; đề chỉ quy định đối tượng nhận chênh lệch đã được duyệt, không cho một mã receiver cụ thể.
4. Tính các khoản cuối kỳ cần thiết theo cấu hình; nếu 500.000 đồng overhead đã ghi rồi thì không tính thêm lần nữa.
5. Chạy chế độ test hoặc xem log trước khi ghi thực.
6. Chỉ trong môi trường huấn luyện và khi được phép, ghi quyết toán rồi đọc lại chứng từ và số dư lệnh.

Với luồng quyết toán định kỳ cổ điển ở hệ thống có hỗ trợ, SAP liệt kê KKS2 cho variance calculation riêng lẻ và KO88 cho settlement riêng lẻ. Không áp dụng máy móc cho tenant dùng event-based production accounting. Xem [Transaction Codes in Cost Object Controlling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ebc64252eaa43507e10000000a441470.html?locale=en-US&state=PRODUCTION&version=2025.002).

Yêu cầu của phép thử là chuyển đủ chênh lệch còn lại sang đối tượng nhận được duyệt, để số dư MO-06 về 0. Không mặc định lấy CC-01 của lệnh bảo trì làm receiver cho lệnh sản xuất.

Số dư về 0 chưa đủ chứng minh đúng. Vẫn phải kiểm tra receiver, kỳ, khoản chuyển và chứng từ đảo nếu có. Một bút toán bù sai đối tượng cũng có thể làm tổng số dư nhìn có vẻ đúng.

## 9. Mẫu bảng làm việc trước khi tự đối chiếu

Hoàn thành các ô trống từ chứng từ thực tế:

| Chỉ tiêu | Tại 15/06 | Cuối 17/06 |
|---|---:|---:|
| Đạt lần đầu đang chờ nhập | … | … |
| Đang chờ làm lại hoặc tái kiểm | … | … |
| Tổng hàng đạt của MO-06 | … | … |
| Tổng hàng loại của MO-06 | … | … |
| Thành phẩm đã nhập kho | … | … |
| Thành phẩm đã xuất PX-06 | … | … |
| Tồn thành phẩm | … | … |

| Khoản đối chiếu | Công thức hoặc chứng từ của bạn | Kết quả |
|---|---|---:|
| Tồn thân | … | … |
| Tồn vòng G1 | … | … |
| Vòng G1 đang trên hàng đạt | … | … |
| Vòng G1 trên hàng loại | … | … |
| Vòng tháo bỏ | … | … |
| Chi phí vật tư | … | … |
| Nhân công và chi phí chung | … | … |
| Tổng chi phí thực tế | … | … |
| Giá trị nhập kho | … | … |
| Chênh lệch trước quyết toán | … | … |
| Tồn thành phẩm theo giá chuẩn | … | … |
| Giá vốn PX-06 theo giá chuẩn | … | … |
| Số dư sau quyết toán thử | … | … |

Bổ sung một dòng nhận xét nếu số báo cáo không bằng số tính tay, chỉ rõ số chứng từ cần kiểm tra. Không thay số tính tay bằng số trên màn hình để hai cột trông giống nhau.

## 10. Tự đối chiếu: vật tư và sản lượng

### 10.1. Tồn nguyên vật liệu cuối nhánh chính

| Vật tư | Đầu kỳ | Xuất ban đầu | Xuất làm lại | Tồn cuối |
|---|---:|---:|---:|---:|
| Thân | 105 | 100 | 0 | 5 |
| Vòng G1 | 220 | 200 | 6 | 14 |

Tổng 206 vòng xuất không có nghĩa là sản xuất 103 bộ. Hai trăm vòng là bộ vật tư ban đầu cho 100 bộ; 6 vòng bổ sung dùng thay đúng 6 vòng cũ trên 6 bộ cần làm lại.

Cân bằng vật chất cuối:

| Nơi đi của vòng đã xuất | Số vòng |
|---|---:|
| Trên 95 bộ đạt | 190 |
| Trên 5 bộ loại | 10 |
| Vòng cũ tháo bỏ trong làm lại | 6 |
| Tổng giải thích được | 206 |

Kiểm tra độc lập: 14 còn kho + 190 trên hàng đạt + 10 trên hàng loại + 6 tháo bỏ = 220 vòng đầu kỳ.

Phân tích theo lô cũng phải khớp:

- G-14: từ 200 vòng xuất ban đầu, 185 còn trên hàng đạt, 9 trên hàng loại và 6 đã tháo bỏ.
- G-16: 6 vòng thay, gồm 5 trên các bộ đạt sau làm lại và 1 trên bộ bị loại sau tái kiểm.
- Không còn vòng G-16 nào thuộc 30 bộ xuất cho KH-06, vì PX-06 lấy từ nhóm đạt lần đầu.

Cách kiểm tra G-14: 90 bộ đạt lần đầu giữ 180 vòng; 5 bộ đạt sau làm lại giữ 5 vòng G-14 và nhận 5 vòng G-16. Hàng loại giữ 8 vòng G-14 trên 4 bộ loại lần đầu, cộng 1 vòng G-14 trên bộ loại sau tái kiểm. Vì mỗi bộ làm lại chỉ thay một vòng, không được chuyển cả hai vòng của bộ đó sang lô G-16.

### 10.2. Kết quả từng mốc

Tại 15/06:

- 90 bộ hoàn tất, chưa nhập kho.
- 6 bộ đang làm lại.
- 4 bộ loại.
- Cân bằng vật lý: 90 + 6 + 4 = 100.

Theo giả định WIP của đề:

    6 × (50.000 + 2 × 5.000) = 360.000 đồng

Con số này là định giá dở dang kiểm thử tại một thời điểm. Không cộng 360.000 đồng vào chi phí cả lệnh, vì vật tư của 6 bộ đã nằm trong chi phí xuất ban đầu.

Cuối 17/06:

    Hàng đạt = 90 + 5 = 95 bộ
    Hàng loại = 4 + 1 = 5 bộ
    Chờ làm lại hoặc tái kiểm = 0 bộ
    95 + 5 = 100 bộ đầu vào lắp ráp
    Tồn thành phẩm = 95 nhập − 30 xuất = 65 bộ

Nếu dùng TP-14 và TP-16, tồn gồm 60 bộ TP-14 và 5 bộ TP-16. Lượng làm lại 6 không được cộng thành 101 bộ đạt, 106 bộ sản xuất hoặc một lần nhập 6 bộ riêng ngày 16/06.

## 11. Tự đối chiếu: chi phí và giá trị tồn

### 11.1. Chi phí thực tế MO-06

| Khoản | Phép tính | Số tiền |
|---|---|---:|
| Thân | 100 × 50.000 | 5.000.000 |
| Vòng G1 ban đầu | 200 × 5.000 | 1.000.000 |
| Vòng G1 làm lại | 6 × 5.000 | 30.000 |
| Nhân công ban đầu | Theo đề | 1.000.000 |
| Chi phí chung | Theo đề, một lần | 500.000 |
| Nhân công làm lại | CF-16, một lần | 120.000 |
| Tổng | Cộng các khoản thực tế | 7.650.000 |

Sáu vòng thay làm tăng chi phí vật tư thêm 30.000 đồng. Không giảm chi phí bằng giá trị 6 vòng cũ nếu không có nghiệp vụ thu hồi giá trị được đề cho phép.

### 11.2. Giá nhập tiêu chuẩn và chênh lệch

    Giá trị nhập kho = 95 × 75.000 = 7.125.000 đồng
    Chênh lệch trước quyết toán = 7.650.000 − 7.125.000
                                = 525.000 đồng bất lợi

Đây là chênh lệch tổng của tình huống, chưa phải bảng phân loại variance category do SAP tính. Không tự gọi toàn bộ 525.000 đồng là chi phí làm lại hoặc phế phẩm.

Một cách phân tích số học để giải thích tổng, không thay thế kết quả variance calculation:

| Thành phần giải thích | Số tiền |
|---|---:|
| Chênh giữa chi phí ban đầu 7.500.000 và mức chuẩn cho 100 bộ là 7.500.000 | 0 |
| Giá chuẩn của 5 bộ không trở thành hàng đạt | 375.000 |
| Vòng bổ sung và công làm lại | 150.000 |
| Tổng giải thích chênh lệch | 525.000 |

Giá thực tế bình quân 7.650.000 / 95 xấp xỉ 80.526,32 đồng/bộ có thể dùng để phân tích quản trị. Không dùng số bình quân đó để sửa giá nhập kho, giá vốn hay giá chuẩn trong phép thử này.

### 11.3. Tồn và giá vốn sau PX-06

    Tồn thành phẩm = 65 × 75.000 = 4.875.000 đồng
    Giá vốn 30 bộ đã xuất = 30 × 75.000 = 2.250.000 đồng
    4.875.000 + 2.250.000 = 7.125.000 đồng

Trước khi xem báo cáo phân bổ chênh lệch tiếp theo, phải chứng minh được phép nối giữa giá nhập, tồn và giá vốn ở trên. Không đưa toàn bộ 525.000 đồng vào giá vốn của 30 bộ, cũng không cộng nó vào tồn 65 bộ trong bảng giá chuẩn này.

### 11.4. Số dư lệnh và quyết toán

Theo cách trình bày đối chiếu của bài:

    Chi phí thực tế ghi vào lệnh                       7.650.000
    Giá trị ghi giảm lệnh khi nhập thành phẩm          7.125.000
    Số dư cần xử lý trước quyết toán                     525.000
    Khoản chuyển sang receiver chênh lệch đã duyệt        525.000
    Số dư MO-06 sau quyết toán thử                             0

Đây là bảng nối giá trị, không phải danh sách tài khoản kế toán bắt buộc cho mọi hệ thống. Khi nộp kết quả SAP, đính kèm số chứng từ, receiver và log thực tế.

SAP mô tả cách xử lý chênh lệch khi quyết toán theo phương pháp định giá tại [Settlement in Product Cost by Order or Period](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/5c35d85275c8d142e10000000a4450e5.html). Bài chỉ nghiệm thu bước chuyển chênh lệch và số dư; không giả định đã thực hiện phân bổ actual costing tiếp theo.

## 12. Thử lỗi trên bản sao độc lập

Khôi phục trạng thái đầu vào chuẩn trước từng phép thử. Không cộng giao dịch của bản sao vào kết quả MO-06 chính.

| Phép thử | Cách tạo tình huống | Điều phải kiểm chứng |
|---|---|---|
| Thiếu vòng khi phát hành | Bản sao chỉ có 190 vòng G1 | Thiếu 10 cho kế hoạch ban đầu; kiểm tra thông báo và chính sách release của môi trường. |
| Cấp đủ cho cả làm lại | Bổ sung 16 vòng trước cấp phát trên bản sao thiếu | 190 + 16 đủ 206 vòng, tồn G1 cuối bằng 0. Đây không phải tồn 14 của nhánh chính. |
| Chọn nhầm BOM mới | Trên bản sao, đọc lại hoặc chọn dữ liệu không đúng EC-06 | Phát hiện G2 trong MO-06; lưu sai khác, không sửa nhánh chính để che lỗi. |
| Nhận lặp CF-16 | Gửi lại sự kiện lúc 14:25 | Không có thêm xuất 6 vòng, không có thêm 120.000 đồng công hoặc lượng sản phẩm đạt. |
| Backflush trùng phiếu riêng | Quan sát đề xuất goods movement ở bản sao có tự động | Phát hiện trùng trước post; nếu đã post, đối chiếu và đảo đúng chứng từ theo quy trình được phép. |
| Nhập cả 100 bộ như hàng tốt | Thử trên dữ liệu kiểm thử, không dùng lệnh chính | Hồ sơ chất lượng và bảng cân bằng phát hiện thừa 5 bộ đạt. |
| Cộng WIP vào tổng chi phí | Sửa bảng tính thử, không post SAP | Chi phí bị tăng sai 360.000; phải bỏ dòng cộng trùng. |

Không khẳng định SAP luôn chặn phát hành khi thiếu vật tư: kết quả còn tùy availability check và order control. Tiêu chí nghiệp vụ của bài là người học phải phát hiện thiếu lượng, ghi được cảnh báo hoặc cơ chế chặn thực tế và không tiếp tục cấp phát âm ngoài chính sách đã duyệt.

Trong nhánh CF-16, một phép thử chống lặp chỉ đạt khi kiểm tra chứng từ và số tiền sau lần nhận thứ hai, không phải chỉ khi giao diện báo “thành công”.

## 13. Khoanh vùng khi không khớp

| Dấu hiệu | Kiểm tra trước | Không nên làm |
|---|---|---|
| Tồn G1 là 8 thay vì 14 | Có xuất thêm 6 vòng từ CF-16 hoặc backflush không? | Tạo nhập kho bù không có tham chiếu. |
| Nhân công cao hơn 120.000 đồng so với dự kiến | CF-16 bị ghi lặp hay vừa confirmation vừa hạch toán tay? | Giảm chi phí bằng một khoản bù không truy nguồn. |
| Nhập thành phẩm 100 thay vì 95 | Yield, scrap và auto GR có bị hiểu sai? | Đổi bảng chất lượng cho khớp 100. |
| Chi phí là 8.010.000 | Có cộng thêm WIP 360.000 vào 7.650.000 không? | Coi WIP là một lần tiêu hao vật tư mới. |
| Tồn và giá vốn không cộng về 7.125.000 | Lượng, đơn giá, kỳ và chứng từ đảo của GR/PGI | Dùng giá bình quân phân tích thay cho giá chuẩn. |
| Số dư MO-06 bằng 0 nhưng receiver sai | Settlement rule và chứng từ quyết toán | Kết luận đạt chỉ dựa vào số dư. |
| MO-06 xuất hiện G2 | Ngày chọn dữ liệu chủ, production version, lần đọc lại BOM | Chỉnh sửa BOM chủ dùng chung ngay trong lúc đối chiếu. |

Khi cần sửa, xác định giao dịch gốc và các tác động đi kèm. Đảo confirmation có thể liên quan đến goods movement tự động; phải đọc log và chứng từ trước khi nhập lại. Nếu môi trường chưa có quyền đảo hoặc đã có nghiệp vụ tiếp theo khóa luồng, ghi blocker và xin người phụ trách xử lý, không thử một cách chữa bằng bút toán không liên quan.

## 14. Tiêu chí nghiệm thu và kết luận mẫu

Bài đạt khi có đủ các bằng chứng sau:

- MO-06 giữ đúng B1 theo EC-06; MO-07 đối chứng dùng B2 trên bản sao.
- Cấp đúng 100 thân, 206 vòng G1; tồn nhánh chính là 5 thân và 14 vòng.
- Giải thích được 206 vòng qua sản phẩm đạt, sản phẩm loại và vòng tháo bỏ.
- Mốc 15/06 tách 90 bộ hoàn tất, 6 bộ làm lại, 4 bộ loại; WIP giản lược 360.000 được gắn nhãn đúng.
- Cuối nhánh có 95 bộ đạt, 5 bộ loại, không còn dở dang; nhập 95, xuất 30, tồn 65.
- CF-16 đến muộn và nhận lặp chỉ tạo một bộ tác động; 6 vòng đã cấp riêng không bị xuất lại.
- Tổng chi phí thực tế 7.650.000; giá nhập 7.125.000; chênh lệch 525.000.
- Giá trị tồn 4.875.000 và giá vốn 2.250.000 được đối chiếu trước phân bổ chênh lệch.
- Quyết toán thử đúng receiver, đúng kỳ; số dư về 0 và có chứng từ kiểm chứng.
- Các bản sao thử lỗi không làm thay đổi kết quả của nhánh chính.

Kết luận mẫu cần điền bằng chứng thật:

> MO-06 đã được đối chiếu tại mốc … trong client/tenant …. Sổ lượng khớp theo các chứng từ …. Chi phí thực tế là …, giá trị nhập kho là … và chênh lệch trước quyết toán là …. CF-16 được ghi nhận một lần theo log …. Phần quyết toán [đã kiểm tra test / đã ghi trên sandbox / chưa thực hiện vì …], receiver …. Các điều kiện còn thiếu: ….

Nếu chỉ tính tay mà chưa chạy hệ thống, ghi rõ “đã hoàn thành bảng đối chiếu trên dữ liệu giả lập”. Nếu đã chạy sandbox, nêu phần nào có chứng từ thực tế. Cách kết luận này giữ riêng kiến thức nghiệp vụ, kết quả tính và mức độ hoàn thành thao tác SAP.
