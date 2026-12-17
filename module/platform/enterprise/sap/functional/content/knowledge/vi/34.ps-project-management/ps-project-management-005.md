# Thử ngưỡng cảnh báo và ngưỡng chặn khi đơn mua mới vượt ngân sách còn khả dụng

## Mục tiêu và phạm vi

Bài học thuộc **Quản lý dự án SAP PS** trong SAP Functional. Người học cần kiểm chứng một kiểm soát xuyên phân hệ: đơn mua của MM gán chi phí vào WBS có làm tăng phần ngân sách đã sử dụng của PS hay không, và hệ thống phản ứng đúng trước khi ghi thêm cam kết hay không.

Sau bài này, bạn có thể:

- Tính phần ngân sách còn khả dụng từ ngân sách, thực chi và cam kết mở.
- Phân biệt cảnh báo cho phép tiếp tục với lỗi ngăn lưu đơn mua.
- Thiết kế hai lượt thử độc lập để không cộng nhầm đơn mua của lượt trước.
- Đối chiếu thông báo với trạng thái chứng từ và số dư PS, thay vì chỉ chụp màn hình cảnh báo.
- Khoanh vùng nguyên nhân khi số tính tay đúng nhưng phản ứng của hệ thống sai.

Phần cấu hình dưới đây lấy **SAP PS cổ điển trong SAP ERP hoặc SAP S/4HANA triển khai có chức năng PS tương ứng** làm khung tham chiếu. Tên màn hình, quyền truy cập và cách tổ chức ứng dụng phụ thuộc hệ thống. Không áp dụng nguyên xi đường dẫn IMG cho SAP S/4HANA Cloud Public Edition; cần xác nhận chức năng và cấu hình tương đương của phiên bản đang học. Đây là hướng dẫn thực hành trong môi trường đào tạo hoặc mô phỏng, không phải yêu cầu thay đổi hệ thống thật.

## 1. Đọc đúng “ngân sách còn khả dụng”

**Availability Control**, viết tắt AVC, là kiểm soát khả dụng ngân sách. SAP PS xác định WBS mang ngân sách được kiểm tra, xác định giá trị đã phân bổ sử dụng (*assigned funds/assigned value*) rồi so sánh với cơ sở ngân sách. WBS nhận chi phí có thể nằm dưới WBS mang ngân sách; vì vậy không được suy ra đối tượng kiểm soát chỉ từ dòng đơn mua. Budget profile còn quyết định kiểm tra tổng ngân sách hay theo năm, ngân sách hiện hành hay phần đã giải phóng để sử dụng. [SAP Learning: Configuring Budgeting Functions](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/configuring-budgeting-functions)

Trong mô hình đơn giản của bài, không có WBS con, đối tượng phụ thuộc, chênh lệch tỷ giá hoặc khoản loại trừ:

```text
B = Ngân sách làm cơ sở kiểm tra
A = Thực chi
C = Cam kết còn mở
U = A + C                         Giá trị đã sử dụng
R = B - U                         Ngân sách còn khả dụng

Với đơn mua mới độc lập có giá trị P:
U_dự_kiến = A + C + P
Tỷ_lệ_sử_dụng = U_dự_kiến / B × 100%
R_dự_kiến = B - U_dự_kiến
```

Đây là công thức mô phỏng theo dữ kiện bài, không thay thế định nghĩa assigned value của mọi hệ thống SAP. Khi áp dụng vào dự án khác, phải đối chiếu thành phần nào thực sự được hệ thống đưa vào AVC. SAP có quy tắc xác định assigned values riêng, gồm cả các trường hợp loại trừ và đối tượng liên quan. [SAP Help: Assigned Values for Projects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/f711d553088f4308e10000000a174cb4.html)

### Hai cách hiểu dễ làm sai kết quả

- **Chỉ trừ thực chi:** ngân sách trừ thực chi vẫn có thể còn lớn, nhưng tiền đã cam kết mua cũng cần được tính trong bài.
- **Lấy đơn mua chia cho số khả dụng để thử ngưỡng:** tỷ lệ sử dụng trong bài là tổng giá trị dự kiến chia cho ngân sách cơ sở, không phải riêng đơn mua chia cho số còn lại.

Cảnh báo sớm có thể xuất hiện khi đơn mua **chưa vượt số tiền còn khả dụng**. Đó chính là mục đích của ngưỡng cảnh báo thấp hơn 100%.

## 2. Đề thực hành DV-07: thử trên bản sao WBS-20

Chỉ dùng nhánh **Biến thể kiểm soát WBS** của tình huống DV-07. Không cộng các giao dịch thử vào kết quả kinh doanh tháng 6, tháng 7 hoặc cả dự án PS-07.

### Dữ kiện chung

| Thuộc tính | Giá trị |
|---|---|
| Dự án nguồn của bản sao | PS-07 |
| WBS được thử | WBS-20 |
| Đồng tiền | VND |
| Ngân sách cơ sở | 10.000.000 đồng |
| Thực chi ban đầu | 3.600.000 đồng |
| Cam kết mở ban đầu | 4.000.000 đồng |
| Quy tắc mẫu | Cảnh báo khi vượt 90%, chặn khi vượt 100% |

Trong bài này, coi ngân sách 10 triệu là cơ sở AVC có hiệu lực cho toàn bộ phạm vi thử. Không có thuế, phí bổ sung, ngoại tệ hoặc phân bổ sang WBS khác. Nếu hệ thống dùng ngân sách đã giải phóng, phần giải phóng dùng cho phép thử cũng phải khớp cơ sở 10 triệu; không tự coi ngân sách đã nhập là ngân sách đã được phép sử dụng.

Hai đề nghị mua là **đơn mới độc lập**, không được chuyển từ yêu cầu mua đã nằm trong cam kết 4 triệu:

1. **Lượt A:** thêm đơn mua 2.000.000 đồng.
2. **Lượt B:** trở lại đúng trạng thái ban đầu rồi thử đơn mua 3.000.000 đồng.

### Việc cần làm trước khi xem đáp án

1. Tính số khả dụng ban đầu.
2. Tính tổng sử dụng, tỷ lệ sử dụng và số khả dụng dự kiến cho từng lượt.
3. Dự đoán loại thông báo và khả năng lưu chứng từ.
4. Xác định số cam kết phải thấy sau một lượt lưu thành công.
5. Xác định số cam kết phải giữ nguyên sau một lượt bị chặn.
6. Giải thích vì sao không được chạy lượt B ngay trên trạng thái đã lưu của lượt A.

Giữ phần tính và dự đoán riêng với bằng chứng quan sát. Một con số kỳ vọng không phải bằng chứng hệ thống đã thực hiện kiểm soát đó.

## 3. Chuẩn bị phép thử và cấu hình cần kiểm tra

### 3.1. Chốt đường cơ sở

Trong bản sao đào tạo, ghi lại:

- Hệ thống/client, phiên bản, ngày giờ kiểm tra và người thực hiện.
- Mã bản sao dự án, WBS nhận gán tài khoản và WBS thực sự mang ngân sách kiểm soát.
- Budget profile đang có hiệu lực và trạng thái kích hoạt AVC.
- Phạm vi tổng ngân sách hay ngân sách năm; nếu theo năm, xác nhận năm 2026.
- Cơ sở ngân sách hiện hành hay ngân sách đã giải phóng; đồng tiền và đơn vị hiển thị.
- Báo cáo thực chi và chi tiết cam kết mở chứng minh trạng thái 3,6 triệu và 4 triệu.

Chốt số trước lượt A và chốt lại trước lượt B. Không chỉ ghi “đã hoàn tác” mà thiếu báo cáo xác nhận.

### 3.2. Kiểm tra ngưỡng theo đúng nghiệp vụ đơn mua

Trong PS cổ điển, cấu hình tolerance limits nằm trong IMG tại:

```text
Project System
  → Costs
    → Budget
      → Define Tolerance Limits
```

Cần xác nhận controlling area, budget profile và nhóm nghiệp vụ phù hợp. SAP cho phép ngưỡng theo từng nhóm nghiệp vụ; cấu hình riêng cho một nhóm có thể được ưu tiên thay vì cấu hình chung cho tất cả nhóm. Vì vậy, có dòng cảnh báo trong nhóm chung chưa đủ chứng minh đơn mua sẽ dùng dòng đó. [SAP Help: Business Transaction Group](https://help.sap.com/docs/SAP_ERP/af00d39e5df1457d89e9e619c6b60196/a911d553088f4308e10000000a174cb4.html)

Cấu hình mục tiêu của phép thử là:

| Nội dung | Mục tiêu cần xác nhận |
|---|---|
| Nhóm nghiệp vụ | Purchase order hoặc nhóm tương ứng thực sự áp dụng cho đơn mua |
| Ngưỡng cảnh báo | Mức sử dụng 90%, phản ứng Warning |
| Ngưỡng chặn | Mức sử dụng 100%, phản ứng Error |
| Ngưỡng khác | Không có quy tắc khác làm thay đổi kết quả mà chưa được ghi nhận |
| Tham số tiền | Dùng tỷ lệ trong phép thử này; không tự bổ sung một ngưỡng tuyệt đối |

Trong PS cổ điển, các phản ứng được tài liệu SAP mô tả là cảnh báo [1], cảnh báo kèm thư [2], và lỗi [3]. SAP cũng hỗ trợ tỷ lệ sử dụng hoặc chênh lệch tuyệt đối; nếu đặt đồng thời cả hai, một trong hai điều kiện có thể kích hoạt phản ứng. Do đó phải đọc toàn bộ dòng cấu hình, không chỉ ô phần trăm. [SAP Help: Specifying Tolerance Limits](https://help.sap.com/docs/SAP_ERP/af00d39e5df1457d89e9e619c6b60196/5611d553088f4308e10000000a174cb4.html?locale=en-US)

Bài không cần cấu hình gửi thư. Nếu môi trường sẵn có phản ứng kèm thư, phải ghi rõ khác biệt và không coi việc chưa nhận thư là bằng chứng ngân sách không được kiểm tra.

### 3.3. Chuẩn bị đơn mua để chỉ kiểm tra một biến

Dùng cùng loại đơn mua, cùng cách gán WBS và cùng cơ sở định giá ở hai lượt; chỉ thay giá trị đơn mới. Chọn dữ liệu nhà cung cấp và dữ liệu mua hàng mẫu hợp lệ trong môi trường đào tạo.

Trước khi kiểm tra ngân sách, loại trừ các lỗi không liên quan như thiếu dữ liệu bắt buộc hoặc trạng thái WBS không cho phép nhận gán tài khoản. Nếu đơn không lưu vì thiếu nhà cung cấp thì chưa kiểm chứng được ngưỡng chặn ngân sách.

Không phát hành, gửi cho nhà cung cấp, nghiệm thu, xuất hóa đơn hoặc thanh toán từ phép thử này. Các bước sau đơn mua sẽ đưa thêm biến vào đối chiếu.

## 4. Trình tự kiểm thử có kiểm soát

### Lượt A: đơn mới 2 triệu

1. Mở báo cáo đường cơ sở và xác nhận thực chi 3,6 triệu, cam kết mở 4 triệu.
2. Nhập đơn mới 2 triệu với toàn bộ giá trị gán vào WBS-20 của bản sao.
3. Chạy chức năng kiểm tra chứng từ hoặc thử lưu theo giao diện đào tạo. Ghi lại thao tác nào thực sự kích hoạt kiểm soát.
4. Đọc chi tiết thông báo: loại Warning hay Error, đối tượng ngân sách, số tiền và nội dung liên quan. Không chỉ dựa vào màu biểu tượng.
5. Nếu xuất hiện cảnh báo đúng mục tiêu, trong bản sao được phép ghi thử, xác nhận cảnh báo và lưu.
6. Kiểm tra lại đơn đã được lưu bền vững, đúng giá trị, đúng WBS. Mở lại báo cáo cam kết để đối chiếu mức tăng.
7. Lưu bằng chứng trước/sau. Không dùng riêng số chứng từ làm bằng chứng mọi cập nhật ngân sách đều thành công.

Nếu chỉ nhập rồi thoát mà không lưu, báo cáo sau thử phải vẫn ở đường cơ sở. Khi đó chỉ kết luận đã quan sát cảnh báo ở bước kiểm tra; chưa kết luận đã kiểm chứng cập nhật cam kết.

### Khôi phục giữa hai lượt

Dùng một bản sao độc lập cùng trạng thái ban đầu là cách dễ kiểm soát nhất. Nếu chỉ có một bản sao, xử lý đơn thử A theo quy trình xóa/hủy hoặc phục hồi được môi trường đào tạo cho phép, rồi xác nhận báo cáo quay về thực chi 3,6 triệu và cam kết 4 triệu.

Không giả định đánh dấu xóa tự động trả ngay toàn bộ cam kết ở mọi quy trình. Chỉ tiếp tục khi số liệu đã thực sự khớp. Không bù bằng cách tăng ngân sách hoặc nhập một cam kết âm tùy ý.

### Lượt B: đơn mới 3 triệu

1. Xác nhận lại đường cơ sở giống hệt trước lượt A.
2. Nhập đơn mới 3 triệu gán toàn bộ vào cùng WBS kiểm soát.
3. Kiểm tra hoặc thử lưu và ghi lại lỗi ngân sách.
4. Xác nhận lỗi ngăn lưu đơn mua mới, không chỉ ngăn phát hành một đơn đã được lưu.
5. Thoát an toàn khỏi chứng từ thử. Đối chiếu báo cáo và tra cứu chứng từ để chứng minh không có thêm cam kết 3 triệu đã được ghi.

Một bản nháp hoặc số được cấp trong quá trình xử lý không đồng nghĩa đơn mua đã được hạch ghi thành công. Tiêu chí chặn phải gắn với trạng thái lưu thực tế và số liệu sau thử.

## 5. Tự đối chiếu: số tiền và phản ứng kỳ vọng

### 5.1. Trạng thái ban đầu

```text
Đã sử dụng = 3.600.000 + 4.000.000 = 7.600.000 đồng
Tỷ lệ sử dụng = 7.600.000 / 10.000.000 = 76%
Còn khả dụng = 10.000.000 - 7.600.000 = 2.400.000 đồng
```

Nếu chỉ trừ thực chi, bạn sẽ ra 6,4 triệu và bỏ sót 4 triệu cam kết. Đó không phải số khả dụng của phép thử.

### 5.2. Hai lượt độc lập

Đơn vị trong bảng là **triệu đồng**, trừ cột tỷ lệ.

| Chỉ tiêu | Lượt A: thêm 2 | Lượt B: thêm 3 |
|---|---:|---:|
| Ngân sách cơ sở | 10 | 10 |
| Thực chi ban đầu | 3,6 | 3,6 |
| Cam kết mở ban đầu | 4 | 4 |
| Giá trị đơn mua mới | 2 | 3 |
| Tổng sử dụng dự kiến | 9,6 | 10,6 |
| Tỷ lệ sử dụng dự kiến | 96% | 106% |
| Số khả dụng dự kiến | 0,4 | -0,6 |
| Kết quả mục tiêu | Cảnh báo, có thể tiếp tục lưu | Lỗi ngân sách, không lưu được đơn mới |

**Lượt A:** 96% vượt ngưỡng cảnh báo nhưng chưa vượt ngân sách. Nếu lưu thành công, cam kết mở phải thành 6 triệu, thực chi vẫn 3,6 triệu, số khả dụng còn 0,4 triệu. Đơn mua mới không tự tạo thêm chi phí thực tế trong mô hình này.

**Lượt B:** 106% vượt ngưỡng chặn. Con số âm 0,6 triệu là mức thiếu **dự kiến nếu được ghi**, không phải số thiếu đã được chấp nhận. Khi chặn đúng, thực chi vẫn 3,6 triệu, cam kết vẫn 4 triệu và số khả dụng thực tế vẫn 2,4 triệu.

### 5.3. Phát hiện thử nối tiếp sai

Nếu đã lưu đơn 2 triệu mà không trở về đường cơ sở, sau đó thêm đơn 3 triệu, tổng dự kiến sẽ thành:

```text
3,6 + 4 + 2 + 3 = 12,6 triệu, tức 126%
```

Hệ thống có thể vẫn báo lỗi, nhưng đó không chứng minh ca 106% theo đề. Cần đánh dấu lượt đó không hợp lệ và chạy lại từ đường cơ sở, không sửa đáp án thành 126%.

## 6. Bằng chứng tối thiểu và tiêu chí đạt

Dùng bảng kiểm sau để tránh kết luận chỉ từ một thông báo:

| Lượt | Trước thử | Thông báo khi kiểm tra/lưu | Sau thử | Kết luận |
|---|---|---|---|---|
| A | B = 10; A = 3,6; C = 4 | Cảnh báo ngân sách tại mức dự kiến 96% | Nếu đã lưu: C = 6; A = 3,6; R = 0,4 | Đạt khi cảnh báo và cập nhật cam kết cùng khớp |
| B | B = 10; A = 3,6; C = 4 | Lỗi ngân sách tại mức dự kiến 106% | Không có đơn mới được lưu; C = 4; A = 3,6; R = 2,4 | Đạt khi cả việc chặn và việc không tăng cam kết đều được chứng minh |

Trong biên bản, ghi rõ đơn vị hiển thị. “10” có thể là 10 đồng, 10 nghìn hoặc 10 triệu tùy báo cáo. Lưu dòng chi tiết cam kết theo đơn mua và dòng, không chỉ tổng hợp.

Mẫu ghi nhận:

```text
Mã lượt:
Hệ thống / bản sao / thời điểm:
WBS gán tài khoản:
WBS mang ngân sách được AVC kiểm tra:
Budget profile / cơ sở ngân sách / tiền tệ:
B, A, C trước thử:
Giá trị đơn mới và tỷ lệ tính tay:
Thao tác kích hoạt kiểm tra:
Mã và nội dung thông báo thực tế:
Chứng từ đã lưu hay chưa:
A, C, R sau thử:
Bằng chứng chi tiết:
Kết luận đạt / không đạt / chưa đủ bằng chứng:
```

Không ghi một mã thông báo SAP cố định khi chưa quan sát hệ thống đang học. Mã và cách trình bày thông báo có thể khác; nội dung nghiệp vụ và tác động lưu mới là trọng tâm.

## 7. Khi kết quả lệch kỳ vọng

| Hiện tượng | Điều cần kiểm tra trước | Cách chứng minh |
|---|---|---|
| Cả 2 triệu và 3 triệu đều không có thông báo | AVC đã có hiệu lực chưa; nhóm đơn mua có được kiểm tra không; WBS nào mang ngân sách | Đối chiếu profile, trạng thái và dòng cấu hình thực sự áp dụng |
| Đơn 2 triệu đã bị chặn | Cơ sở có đúng 10 triệu không; phần giải phóng có nhỏ hơn không; có cam kết khác không | Chụp cấu hình cơ sở và chi tiết assigned value trước thử |
| Đơn 3 triệu lưu được | Có phải chỉ dùng Warning không; quy tắc riêng nhóm đơn mua có thay quy tắc chung không | Ghi phản ứng hiệu lực, trạng thái lưu và cam kết sau lưu |
| Số khả dụng khác 2,4 triệu ngay từ đầu | Sai bản sao, sai năm, sai tiền tệ, báo cáo tổng hợp khác cấp hoặc cam kết chưa giải phóng | Lần về chứng từ/dòng tạo số dư; không chỉnh đáp án để khớp màn hình |
| Lưu được nhưng cam kết không tăng như dự kiến | Sai gán WBS, cập nhật cam kết không như mô hình, hoặc có chứng từ trước đó bị thay thế | Tra chi tiết đơn và các dòng cam kết liên quan |
| Không lưu được nhưng không có lỗi ngân sách | Dữ liệu bắt buộc, trạng thái đối tượng hoặc kiểm soát khác đang ngăn thao tác | Tách lỗi khác; chưa kết luận AVC đạt |

Một bẫy riêng là **đơn mua chuyển từ yêu cầu mua đã có cam kết**. Khi chứng từ sau thay thế chứng từ trước trong chuỗi mua hàng, không được mặc định cộng toàn bộ giá trị mới lên cam kết cũ. Bài đã chủ động loại trường hợp này bằng điều kiện “đơn mới độc lập”. Với bài kiểm thử khác, cần đo phần thay đổi ròng của cam kết và đối chiếu chuỗi chứng từ; SAP cũng lưu ý điều kiện gọi kiểm soát khi chuyển từ yêu cầu mua sang đơn mua. [SAP Help: Budget and Availability Control](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361878635.html?locale=en-US)

Không xử lý lỗi bằng cách tắt AVC, đổi lỗi thành cảnh báo hoặc tăng ngân sách chỉ để lưu được chứng từ. Nếu nghiệp vụ thực sự cần thêm ngân sách, đó là một quyết định phê duyệt khác, phải được ghi riêng rồi thiết kế lại phép thử với đường cơ sở mới.

## 8. Thử sát ranh giới và giới hạn của kết luận

Hai lượt 96% và 106% đủ kiểm tra hai nhánh chính, nhưng chưa chứng minh cách xử lý tại đúng điểm ngưỡng.

Nếu mở rộng bài, dùng bản sao riêng, giữ nguyên đường cơ sở rồi thử mức ngay dưới và ngay trên 90%, ngay dưới và ngay trên 100%. Bổ sung ca đúng 90% và đúng 100% để xác nhận cách hệ thống xử lý “chạm ngưỡng” so với quy tắc nghiệp vụ “vượt ngưỡng”. Ghi quy ước ranh giới được chấp thuận và kết quả quan sát; không suy từ ca 96% rằng mọi giá trị bằng 90% đều được xử lý giống nhau.

Chỉ đổi một biến mỗi lượt. Cần lưu giá trị đủ chính xác, tránh số làm tròn trên màn hình làm tỷ lệ 100,004% trông như 100,00%.

Kết quả đạt của bài này chỉ áp dụng cho bản sao, profile, nhóm nghiệp vụ, cơ sở ngân sách và dữ liệu đã ghi trong biên bản. Nó chưa chứng minh mọi loại giao dịch FI/CO hay mọi WBS đều được kiểm soát tương tự.

## Kết luận

Đối chiếu chuẩn của DV-07 là **2,4 triệu còn khả dụng ban đầu**; đơn mới **2 triệu đưa mức sử dụng lên 96% và có cảnh báo**; thử độc lập đơn **3 triệu đưa mức dự kiến lên 106% và phải bị chặn**.

Một phép thử hoàn chỉnh phải nối được ba bằng chứng: **số dự kiến → phản ứng hệ thống → số dư/chứng từ sau thử**. Giữ giao dịch thử tách khỏi sổ kết quả chính của PS-07 và ghi rõ nếu chỉ mô phỏng bằng bảng tính hoặc sổ kiểm thử. Mô phỏng có thể kiểm tra phép tính và thiết kế kỳ vọng, nhưng không chứng minh cấu hình SAP thực sự đã chạy.

