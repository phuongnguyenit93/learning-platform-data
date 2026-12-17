# Chọn phạm vi SAP TM và kiểm tra điều kiện tích hợp với đơn bán, delivery và kho EWM

## 1. Mục tiêu và ranh giới của bài

Một đơn bán được xác nhận không có nghĩa đã có xe, hàng đã được lấy trong kho hay khách đã nhận hàng. SAP Transportation Management (TM) giúp quản lý phần vận chuyển, nhưng phải trao đổi đúng dữ liệu với bộ phận bán hàng, xử lý delivery, kho và kế toán.

Sau bài này, người học cần thực hiện được bốn việc:

1. Lập bảng phạm vi vận tải theo nhu cầu thực tế thay vì chọn chức năng chỉ vì hệ thống có sẵn.
2. Phân biệt đơn bán, delivery, freight unit, freight order và các đối tượng kho.
3. Nêu điều kiện phải kiểm tra trước khi thử luồng SD–TM–EWM.
4. Đặt tiêu chí nghiệm thu bằng chứng từ, lượng hàng, tải trọng, thời điểm và chi phí.

Bài thuộc SAP Functional: trọng tâm là thiết kế quy trình, tham chiếu chứng từ, kiểm soát dữ liệu và bằng chứng nghiệp vụ. Không hướng dẫn cài đặt hạ tầng, không thay quyền truy cập hệ thống thật và không khẳng định một giao diện đã chạy thành công khi mới đọc tài liệu.

Các mã SO-08, DL-81, FO-81 trong tình huống dưới đây là định danh học tập. Khi triển khai trên sandbox, phải lưu cả mã SAP thực sinh ra và mã tham chiếu của bài. Không giả định có thể nhập mọi mã này làm số chứng từ nội bộ.

## 2. TM giải quyết phần nào trong toàn bộ luồng?

Đặt câu hỏi theo đầu ra cần quản lý:

| Câu hỏi nghiệp vụ | Trách nhiệm chính cần làm rõ |
|---|---|
| Khách mua gì, bao nhiêu, giao ở đâu và khi nào? | Bán hàng và dữ liệu đơn bán |
| Lần giao cụ thể có những dòng hàng nào? | Delivery và xử lý giao hàng |
| Hàng nằm ở đâu, kiện nào, lấy đủ chưa? | Quản lý kho, trong bài là EWM |
| Ghép nhu cầu vào chuyến nào, xe có đủ tải không? | Lập kế hoạch vận tải |
| Ai chở, chuyến đã chạy và khách đã nhận chưa? | Điều hành và theo dõi vận tải |
| Cước phải chấp nhận bao nhiêu và ai chịu chi phí? | Tính cước, đối chiếu và kế toán |
| Hóa đơn bán và khoản phải thu có đúng không? | Billing và kế toán công nợ |

Tài liệu tổng quan của SAP mô tả TM có các nhóm chức năng như lập kế hoạch, quản lý freight order, thực hiện vận tải và quyết toán cước. Đây là bản đồ chức năng để chọn phạm vi, không phải bằng chứng mọi chức năng đều đã được bật trong một hệ thống cụ thể. [SAP Help: Transportation Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/3dbac2009df0459da845e03e6802817f.html?locale=en-US)

**Kết luận thiết kế của bài:** TM không thay thế tồn kho EWM, không tự xác nhận khách trả hàng và không thay thế sổ phải thu. Kết quả đúng phải là nhiều đối tượng nhất quán, không phải ép mọi thông tin vào một freight order.

### 2.1. Chọn phạm vi tối thiểu trước, mở rộng theo yêu cầu

| Phạm vi | Đầu ra cần có | Câu hỏi phải trả lời trước khi chọn |
|---|---|---|
| Lập chuyến và theo dõi thực hiện | Gán nhu cầu đúng chuyến, đúng tải và lịch | Ai duyệt lịch, ai cập nhật thực tế? |
| Tính cước và đối chiếu | Khoản cước có căn cứ và không trùng | Biểu cước, phụ phí, người duyệt ở đâu? |
| Tích hợp kho | Delivery, hàng sẵn sàng và thông tin chuyến khớp | EWM nằm ở đâu, mô hình tích hợp nào? |
| Tối ưu hóa tự động | Đề xuất có thể giải thích và kiểm tra | Có đủ dữ liệu tuyến, thời gian, tải, ràng buộc chưa? |
| Cộng tác nhà vận tải | Lịch sử đề nghị, chấp nhận hoặc từ chối | Kênh trao đổi và trách nhiệm phản hồi là gì? |
| Theo dõi sự kiện nâng cao | Mốc thực tế và ngoại lệ có nguồn | Nguồn sự kiện, định danh, múi giờ, quyền sửa? |

Ca chính chỉ yêu cầu hai chuyến đã biết, tải trọng, liên kết kho, thay đổi lịch, đối chiếu cước và xử lý thông tin đến muộn. Vì vậy có thể thiết kế bài thử đầu tiên bằng lập kế hoạch có kiểm soát, chưa cần giả lập một bộ tối ưu tuyến.

Không suy ra quyền sử dụng từ tên “basic”, “advanced” hay từ việc nhìn thấy một ứng dụng. Khi lập phạm vi dự án, cần xác nhận riêng phiên bản, edition, hợp đồng sử dụng, cấu hình và vai trò. Bài này không kết luận về quyền cấp phép của một khách hàng.

## 3. Phân biệt những đối tượng thường bị nhầm

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Sales order | Nhu cầu bán 75 chiếc cho khách | Một lần xuất kho duy nhất |
| Outbound delivery | Phần hàng cụ thể của lần giao | Một xe hoặc một hóa đơn bán |
| Freight unit (FU) | Đơn vị nhu cầu dùng cho lập kế hoạch vận tải | Mỗi chiếc hàng hay một HU bắt buộc |
| Freight order (FO) | Đối tượng quản lý việc tổ chức chuyến vận tải | Bút toán xuất kho hoặc phương tiện vật lý |
| Warehouse task | Công việc lấy, chuyển hoặc xử lý hàng trong kho | Chứng nhận khách đã nhận hàng |
| Handling unit (HU) | Đơn vị đóng gói và nội dung hàng | Xe, TU hoặc FO |
| Transportation unit (TU) của EWM | Đối tượng trong mô hình vận chuyển phía EWM khi kịch bản sử dụng nó | Mọi mô hình tích hợp TM–EWM |

Tên FU và FO không tạo một tỷ lệ cố định cho mọi dự án. Một đơn có thể tách giao; một chuyến có thể chứa nhiều nhu cầu. Cần xem quy tắc tạo và gộp nhu cầu của cấu hình được chọn.

Ví dụ về quan hệ của ca chính:

```text
SO-08: 75 chiếc
  ├─ DL-81: 50 chiếc ── nhu cầu vận tải liên quan ── FO-81
  └─ DL-82: 25 chiếc ── nhu cầu vận tải liên quan ── FO-82

FO-81/FO-82:
  tham chiếu nguồn, tải, lịch, nhà vận tải, thực tế và cước

EWM:
  vị trí/kiện, nhiệm vụ lấy hàng, xác nhận và bằng chứng xuất
```

Sơ đồ biểu diễn quan hệ nghiệp vụ cần đối chiếu, không ấn định số FU mà hệ thống phải tạo. Trong sandbox phải ghi số FU thực tế, cách chúng liên kết với dòng nguồn và lý do tách/gộp.

## 4. Chọn kiến trúc trước khi chọn màn hình thao tác

### 4.1. Lập kế hoạch theo đơn hay theo delivery?

SAP có kịch bản lập kế hoạch vận tải dựa trên đơn hoặc delivery, với kết quả được phối hợp với EWM. Người thiết kế phải xác định điểm phát sinh nhu cầu và cách cập nhật khi chứng từ nguồn thay đổi. [SAP Help: Delivery- and Order-Based Planning, Outbound](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9e4c7843349e4fec94eace1636f70f10.html)

| Lựa chọn | Điểm có ích | Rủi ro cần kiểm thử |
|---|---|---|
| Theo đơn | Có nhu cầu sớm để chuẩn bị vận tải | Lịch và số lượng còn có thể thay đổi trước khi tạo delivery |
| Theo delivery | Bám các lần giao cụ thể | Kế hoạch bắt đầu muộn hơn nếu delivery được tạo sát giờ xuất |
| Kết hợp các giai đoạn | Lập kế hoạch sớm rồi đối chiếu dữ liệu giao thực | Tạo nhu cầu trùng nếu quan hệ kế thừa không đúng |

**Lựa chọn cho phép thử đầu của bài:** dùng luồng theo delivery cho DL-81 và DL-82 để giữ phạm vi nhỏ, dễ đối chiếu. Đây là lựa chọn sư phạm, không phải cấu hình tối ưu mặc định của SAP.

Nếu sandbox chỉ hỗ trợ luồng theo đơn, vẫn có thể làm bài nhưng phải ghi rõ sự khác biệt, chứng minh khi tách delivery không làm tổng nhu cầu tăng từ 75 thành 150 chiếc. Không tạo cả hai luồng độc lập rồi coi số lượng dư là bình thường.

### 4.2. Không trộn mô hình EWM TU với Advanced Shipping and Receiving

SAP phân biệt tích hợp TM–EWM dựa trên EWM transportation unit với tích hợp dựa trên freight order theo Advanced Shipping and Receiving (ASR). Phải chọn đúng tài liệu cho mô hình và phiên bản của hệ thống. [SAP Help: Integration with Extended Warehouse Management](https://help.sap.com/docs/sap_s4hana_on-premise/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/bd1fbe54f20dc40ae10000000a441470.html)

Đối với ASR cho embedded EWM, tài liệu SAP nêu mô hình dựa trên freight order và không sử dụng EWM TU hoặc EWM vehicle. Vì vậy không được đặt “đã tạo EWM TU” làm điều kiện nghiệm thu bắt buộc của chính mô hình đó. [SAP Help: ASR for Embedded EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/c34f79e13e0c4de7ae72d8741cb25384.html?locale=en-us)

Bảng quyết định nên được điền trước khi tạo chứng từ thử:

| Mục phải xác nhận | Giá trị cần ghi từ hệ thống thử |
|---|---|
| Sản phẩm, edition, release | Phiên bản cụ thể, không chỉ ghi “S/4HANA” |
| Bố trí ứng dụng | Embedded hay các thành phần ở hệ thống khác |
| Nguồn nhu cầu | Theo đơn, theo delivery hoặc luồng kết hợp đã thiết kế |
| Mô hình TM–EWM | Dựa trên EWM TU hay ASR được phiên bản hỗ trợ |
| Kho trong phạm vi | K01 được ánh xạ vào kho SAP nào |
| Chủ sở hữu trạng thái | Bộ phận nào xác nhận từng mốc |
| Giám sát lỗi | Công cụ phù hợp với giao diện thực dùng |
| Phạm vi đã chứng minh | Đọc tài liệu, kiểm tra cấu hình hay đã chạy chứng từ |

Không sao chép đường dẫn cấu hình hoặc tên ứng dụng từ một edition khác rồi đánh dấu lỗi nếu sandbox không có. Tài liệu TM của SAP S/4HANA Cloud Public Edition là một nhánh sản phẩm riêng cần đối chiếu đúng phạm vi hỗ trợ. [SAP Help: TM in Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/6486beeb38114fdc94261ef2829d5b03.html)

## 5. Điều kiện tích hợp cần kiểm tra

Điều kiện kỹ thuật kết nối chỉ là một phần. Một giao diện báo nhận thành công vẫn có thể mang sai mã hàng, đơn vị đo hoặc thời gian.

### 5.1. Ma trận điều kiện và bằng chứng

| Nhóm | Điều kiện cần xác nhận | Bằng chứng chấp nhận |
|---|---|---|
| Tổ chức | Kho, điểm xuất và đơn vị nghiệp vụ có ánh xạ nhất quán | Bảng ánh xạ đã duyệt, một chứng từ mẫu có đúng nguồn/đích |
| Đối tác | Khách và nhà vận tải được nhận diện đúng vai trò | Mã SAP và tham chiếu nghiệp vụ truy ngược được |
| Sản phẩm | HH-08 có đơn vị chiếc, quy đổi và trọng lượng đúng | 50 chiếc được hiểu là 50 kg trong ca thử |
| Địa điểm | Nơi lấy, nơi giao và múi giờ được xác định | Lịch hiển thị và báo cáo không lệch do chuyển múi giờ |
| Phương tiện | Sức chở mẫu 50 kg có nguồn và đơn vị rõ | Kế hoạch 55 kg bị phát hiện không khả thi |
| Nhu cầu | Chứng từ nguồn thực sự thuộc phạm vi TM | Có nhu cầu vận tải và tham chiếu đúng dòng delivery |
| Kho | Delivery được nhận và có thể thực hiện ở EWM | Đối chiếu dòng, lượng, kiện và trạng thái kho |
| Thay đổi | Đổi lịch và lượng có quy tắc cập nhật | Bản trước/sau, người duyệt và ảnh hưởng kế hoạch |
| Sự kiện | Phân biệt thời điểm xảy ra và thời điểm nhận tin | Nhật ký có cả hai mốc cùng định danh gốc |
| Cước | Biểu cước, phụ phí và đối tượng hạch toán được chốt | Bảng tính tái lập được từ chuyến và lượng giao |
| Phân quyền | Người lập không tự duyệt mọi ngoại lệ | Nhật ký phê duyệt phù hợp vai trò |
| Xử lý lỗi | Có chủ sở hữu và cách gửi lại có kiểm soát | Một lỗi thử được xử lý mà không nhân đôi chứng từ |

Đây là bảng điều kiện kiểm thử nghiệp vụ đề xuất cho tình huống, không phải danh sách thao tác cấu hình đầy đủ của SAP.

### 5.2. Hợp đồng dữ liệu cần có gì?

Với mỗi điểm chuyển SD/Delivery–TM–EWM, người học nên mô tả ít nhất:

- Hệ thống nguồn và hệ thống nhận.
- Loại đối tượng, mã gốc, dòng gốc và phiên bản thay đổi nếu giao diện hỗ trợ.
- Sản phẩm, lượng, đơn vị đo, trọng lượng và địa điểm.
- Mốc kế hoạch, mốc thực tế, múi giờ và giờ nhận thông điệp.
- Trạng thái nghiệp vụ cần cập nhật, điều kiện cho phép cập nhật.
- Định danh dùng để phát hiện gửi lại và cách xử lý bản trùng.
- Người chịu trách nhiệm khi trạng thái hai bên chưa khớp.

Không khẳng định một trường cụ thể luôn có tên giống nhau trong mọi API. Đây là các ý nghĩa dữ liệu phải ánh xạ sang giao diện thực tế.

### 5.3. Không “chữa” sai tích hợp bằng sửa số lượng thủ công

Nếu EWM đã xuất 25 chiếc mà TM chưa thấy cập nhật, không tạo thêm delivery 25 chiếc để ép báo cáo khớp. Cần:

1. Xác nhận nghiệp vụ vật lý đã xảy ra hay chưa.
2. Tìm chứng từ và định danh tham chiếu ban đầu.
3. Kiểm tra dữ liệu đã gửi, đã nhận và trạng thái xử lý.
4. Sửa nguyên nhân trong phạm vi được duyệt.
5. Gửi lại hoặc xử lý lại đúng đối tượng theo quy trình hỗ trợ.
6. Đối chiếu không phát sinh thêm lần xuất, lần chở hoặc cước trùng.

Một lần gửi lại thông tin không phải một giao dịch vật lý mới.

## 6. Tình huống TM-08: phạm vi thử cho công ty TM01

### 6.1. Dữ kiện cần dùng

Ca chính ở kho K01 trong tháng 06/2026, giờ Việt Nam. Hàng HH-08 tính theo chiếc, mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg.

Các dữ kiện nền:

- PO-08 mua 100 chiếc, giá 100.000 đồng/chiếc.
- Ngày 04/06 nhập 60 chiếc lô L8 trong HU-81 tại A01.
- Ngày 07/06 nhập 40 chiếc cùng lô trong HU-82 tại A02.
- SO-08 bán chịu 75 chiếc cho KH-08, giá 160.000 đồng/chiếc.
- DL-81 giao 50 chiếc từ A01 bằng FO-81 ngày 10/06.
- DL-82 giao 25 chiếc từ A02 bằng FO-82 ngày 11/06.
- Ngày 12/06 lúc 08:00 lập AR-08 trị giá 12.000.000 đồng.
- Ngày 12/06 lúc 10:00 nhận RT-08: khách trả 5 chiếc từ DL-82 vào HU-RT08 tại A02. Hàng đủ điều kiện bán; giảm phải thu 800.000 đồng bằng CM-08.
- Tác vụ lấy 25 chiếc của DL-82 và yêu cầu RT-08 đều có lần gửi lại cùng mã. Không được thực hiện lần hai.

Các thời điểm của vận tải:

| Chuyến | Xuất kho thực tế | Hẹn đầu | Hẹn đã duyệt gần nhất | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt dời lịch FO-82 lúc 09:00 ngày 10/06. Phiếu xuất DL-82 tới ERP ngày 12/06, trước RT-08, nhưng phải giữ ngày xuất thực 11/06 và tham chiếu DL-82.

### 6.2. Cước và các khoản phải tách biệt

Cước giao cho khách của mỗi chuyến:

```text
200.000 đồng + 8.000 đồng × kg thực giao + phụ phí 50.000 đồng
```

VC-02 yêu cầu tổng 1.150.000 đồng vì lặp một phụ phí. Chỉ chấp nhận số đúng sau điều chỉnh; chi phí giao khách hạch toán riêng vào chi phí bán hàng và chưa chi.

Ngày 15/06 có hóa đơn cước mua IN-08 của VC-01 trị giá 1.000.000 đồng, phân bổ cho 100 chiếc. Đây là cước mua của lô hàng, không phải cước FO-81/FO-82. Thuế, chiết khấu và chênh lệch tỷ giá trong ca chính đều bằng 0.

### 6.3. Các dữ kiện chưa có không được tự bịa

Bộ đề chưa cho biển số xe, thời gian tới cổng, thời điểm xếp hàng xong, thể tích hàng hay số cửa kho. Không điền một mốc “thực tế” chỉ để sơ đồ đủ bước.

Nếu phép thử yêu cầu kiểm tra thể tích hoặc lịch cửa kho, cần bổ sung dữ liệu thử được phê duyệt và ghi rõ đó là dữ liệu mở rộng, không thay đổi kết quả chuẩn của ca chính.

## 7. Thiết kế phép thử tích hợp nhỏ nhất

### Bước 1 — Chốt phạm vi trên một trang

Ghi rõ:

- Luồng outbound cho hai delivery của SO-08.
- Nguồn nhu cầu theo delivery trong phép thử đầu.
- Mô hình TM–EWM mà sandbox thực sự hỗ trợ.
- Không tối ưu tuyến tự động trong vòng thử đầu.
- Có kiểm tra tải trọng, lịch, phản hồi kho, sự kiện đến muộn và cước.
- Không gửi thông điệp cho nhà vận tải thật, không ghi sổ hoặc thanh toán trên hệ thống sản xuất.

Tách vai trò: người lập kế hoạch, người thực hiện kho, người duyệt đổi lịch và người đối chiếu cước. Một người có thể đóng nhiều vai trong lớp học, nhưng bảng bằng chứng vẫn phải phân biệt trách nhiệm.

### Bước 2 — Kiểm tra một dòng delivery đi qua hết luồng

Bắt đầu bằng DL-81:

1. Ghi nhận mã delivery và dòng chứa HH-08.
2. Xác nhận lượng 50 chiếc và trọng lượng 50 kg.
3. Kiểm tra nhu cầu vận tải mang đúng tham chiếu nguồn.
4. Gán vào chuyến tham chiếu FO-81 với giới hạn 50 kg.
5. Kiểm tra phía kho nhận đúng thông tin cần thiết của mô hình được chọn.
6. Theo dõi xác nhận kho và thông tin thực hiện về đúng đối tượng.
7. Lưu chuỗi liên kết từ SO-08 tới delivery, nhu cầu, chuyến và bằng chứng kho.

Nếu bước 3 thất bại, phải xử lý nguyên nhân trước khi mở rộng sang hai chuyến. Không điền một FU bằng tay chỉ để che mất việc chứng từ nguồn chưa được tích hợp, trừ khi bài thử đã công bố rõ đó là mô phỏng thủ công.

### Bước 3 — Mở rộng sang DL-82 và thay đổi lịch

DL-82 mang 25 chiếc, 25 kg. Liên kết với FO-82 và lịch đã được khách duyệt sang ngày 11/06.

Cần lưu cả lịch ban đầu lẫn lịch thay thế có phê duyệt. Nếu chỉ lưu lịch cuối cùng, không giải thích được vì sao báo cáo theo cam kết gốc khác báo cáo theo lịch mới.

Đổi lịch không được tạo thêm 25 chiếc nhu cầu độc lập. Cần đối chiếu tổng lượng còn hiệu lực của nguồn SO-08 sau cập nhật.

### Bước 4 — Đối chiếu sự kiện đến muộn

Khi tiếp nhận phiếu DL-82 ngày 12/06:

- Thời điểm xuất thực vẫn là 11/06 08:30.
- Thời điểm hệ thống nhận là 12/06 07:30.
- Khóa đối chiếu vẫn là DL-82 và chuyến FO-82 đã tồn tại.
- Không tạo chuyến mới ngày 12/06 chỉ vì thông tin tới muộn.
- Không ghi nhận lần xuất thứ hai.

Sau đó mới xử lý RT-08 theo thứ tự của ca thử. Hàng trả là quy trình liên quan delivery gốc, không tự động đồng nghĩa có thêm một chuyến trả hàng do TM quản lý. Chỉ đưa vận tải chiều về vào phạm vi khi có yêu cầu và dữ kiện phù hợp.

### Bước 5 — Đối chiếu kho và cước

Sau xuất và trả hàng, kiểm tra lượng theo vị trí, kiện và lô. Với cước, kiểm tra từng thành phần và tổng được chấp nhận.

Không dùng “trạng thái xanh” của FO để thay thế các phép kiểm tra này. Một chuyến có đủ thông tin vận tải nhưng vẫn có thể liên kết sai delivery hoặc bị tính phụ phí hai lần.

## 8. Đặt tiêu chí nghiệm thu có thể kiểm chứng

| Mã | Tiêu chí | Bằng chứng tối thiểu |
|---|---|---|
| AC-01 | Nguồn nhu cầu không bị nhân đôi | Đối chiếu SO-08, hai delivery và lượng nhu cầu còn hiệu lực |
| AC-02 | DL-81 thuộc đúng FO-81, DL-82 thuộc đúng FO-82 | Mã dòng nguồn, mã nhu cầu và mã chuyến liên kết |
| AC-03 | Hai chuyến không vượt 50 kg mỗi chuyến | Bảng tải trọng 50 kg và 25 kg |
| AC-04 | Chỉ lấy/xuất 25 chiếc một lần cho DL-82 | Chứng từ kho và lịch sử gửi lại tác vụ |
| AC-05 | Thay đổi lịch FO-82 có người duyệt | Lịch cũ, lịch mới, mốc duyệt 10/06 09:00 |
| AC-06 | Đo giờ giao theo lịch đã duyệt | Giờ khách nhận so với đúng lịch của từng chuyến |
| AC-07 | Thông tin DL-82 tới muộn không tạo chuyến mới | Cùng tham chiếu gốc, hai mốc thời gian riêng |
| AC-08 | RT-08 không tạo giảm trừ hoặc kiện trùng | Một lần nhận 5 chiếc, một CM-08 và một HU-RT08 |
| AC-09 | Cước giao khách đúng và tách cước mua | Bảng tính từng chuyến, đối chiếu VC-02 và IN-08 |
| AC-10 | Kết quả đọc tài liệu không bị ghi là đã chạy | Nhật ký phân loại bằng chứng theo mức kiểm chứng |

Tên AC-01…AC-10 là mã tiêu chí của bài, không phải trạng thái chuẩn hoặc tên ứng dụng SAP.

Các ảnh màn hình nên đi kèm số chứng từ, hệ thống thử, thời điểm và người thực hiện. Một ảnh chỉ có nhãn trạng thái nhưng không nhận ra chứng từ nguồn là bằng chứng yếu.

## 9. Các phép thử lỗi bắt buộc

Mỗi nhánh dưới đây phải bắt đầu từ bản sao hoặc trạng thái khôi phục đã xác định. Không cộng kết quả của các nhánh vào ca chính.

### 9.1. Cùng tuyến không có nghĩa được ghép vào một xe

Dùng hai đơn độc lập có tải 30 kg và 25 kg, cùng tuyến. Xe tối đa 50 kg.

- Yêu cầu: đánh giá kế hoạch ghép một chuyến.
- Kết quả cần quan sát: nhận diện tổng tải vượt giới hạn.
- Cách xử lý nghiệp vụ: chia kế hoạch hoặc xin phương tiện phù hợp theo phạm vi đã duyệt.
- Nếu nhà vận tải từ chối chuyến thứ hai: giữ 25 kg chưa được phân công và cập nhật dự kiến. Không tự đánh dấu đã giao.

Cần xác định sandbox áp dụng kiểm tra, cảnh báo hay chặn ở bước nào. Nếu chỉ cảnh báo, phải có kiểm soát không phát hành kế hoạch không khả thi. Không khẳng định mọi cấu hình SAP tự chặn cùng một cách.

### 9.2. Máy quét gửi lại xác nhận lấy 25 chiếc

Giữ nguyên định danh tác vụ DL-82. Gửi lại thông tin theo cách thử được hỗ trợ, không thực hiện lại việc lấy hàng vật lý.

Đối chiếu:

- Tổng lượng đã lấy của yêu cầu vẫn là 25.
- Không tạo thêm lần xuất 25.
- Nhật ký thể hiện bản gửi lại đã được nhận diện hoặc xử lý mà không nhân đôi nghiệp vụ.
- Các bên không phải sửa tồn bằng một chứng từ bù không có căn cứ.

### 9.3. Delivery đổi lượng sau khi đã lập kế hoạch

Trong nhánh độc lập, đã lấy 25 nhưng khách giảm còn 20 trước xuất:

- Phải xử lý 5 chiếc trở về A02 theo quy trình kho.
- Lượng hiệu lực trong delivery, nhu cầu vận tải và kế hoạch phải được đối chiếu lại.
- Không giữ tải 25 kg như thể vẫn xuất đủ.
- Không áp dụng kết quả 20 chiếc vào ca chính đã quy định xuất 25.

Mục tiêu là kiểm tra sự nhất quán của thay đổi, không chỉ sửa một con số trên FO.

### 9.4. Nhầm đơn vị đo

Trong bản sao, làm cho dữ liệu nhận được không thống nhất giữa chiếc và kg.

Yêu cầu: phát hiện lỗi qua trọng lượng kỳ vọng của HH-08, kiểm tra quy đổi ở điểm nguồn và điểm nhận. Không sửa sức chở của xe lên một giá trị rất lớn để kế hoạch “đạt”.

### 9.5. Nhận DL-82 muộn và yêu cầu tạo chuyến mới

Cho thông tin tới lúc 12/06 07:30 với cùng tham chiếu DL-82.

Yêu cầu: liên kết vào chuyến hiện hữu, giữ mốc thực tế, ghi nhận độ trễ thông tin. Nếu thiết kế không tìm được đối tượng gốc thì đưa vào luồng ngoại lệ có người xử lý, không mặc nhiên tạo mới.

### 9.6. Lặp phụ phí

Đưa yêu cầu 1.150.000 đồng của VC-02 vào bước đối chiếu. Người học phải tìm được khoản sai, không chia chênh lệch vào giá mua HH-08 để làm tổng cân bằng.

## 10. Bài thực hành: tự lập hồ sơ phạm vi và kiểm thử

Không xem phần tự đối chiếu ngay. Dùng dữ kiện mục 6 và tạo các đầu ra sau trong sổ bài tập hoặc sandbox được phép.

### Phần A — Quyết định phạm vi

1. Viết một đoạn giải thích vì sao vòng thử đầu chọn theo delivery.
2. Chỉ ra điểm kiểm tra tránh tạo nhu cầu trùng nếu về sau thêm lập kế hoạch theo đơn.
3. Điền bảng kiến trúc ở mục 4 bằng thông tin thật của sandbox, hoặc đánh dấu “chưa xác minh” nếu chưa có quyền truy cập.
4. Nêu EWM TU có thuộc mô hình đã chọn hay không và dẫn căn cứ đúng release.
5. Liệt kê hai chức năng vận tải chưa cần đưa vào vòng thử đầu cùng lý do.

### Phần B — Truy chứng từ và lượng

Lập bảng sau, điền mã SAP thực nếu đã chạy:

| Tham chiếu | Mã SAP thực | Dòng nguồn | Lượng | Trọng lượng | Đối tượng kế tiếp | Bằng chứng |
|---|---|---|---:|---:|---|---|
| SO-08 |  |  |  |  |  |  |
| DL-81 |  |  |  |  |  |  |
| DL-82 |  |  |  |  |  |  |
| FO-81 |  |  |  |  |  |  |
| FO-82 |  |  |  |  |  |  |

Sau RT-08, đối chiếu từng kiện còn ở A01 và A02. Giải thích vì sao hàng trả phải giữ riêng trong HU-RT08 dù cùng lô L8.

### Phần C — Thời gian và cước

1. Tính chênh lệch giao nhận của hai chuyến theo lịch đã duyệt.
2. Tính riêng độ trễ thông tin DL-82 tới ERP.
3. Tính thêm chênh lệch FO-82 theo lịch gốc và giải thích vì sao không ghi đè kết quả theo lịch mới.
4. Tính cước từng chuyến, tổng đúng và khoản yêu cầu sai.
5. Phân biệt 1.000.000 đồng cước mua với cước giao khách.
6. Giải thích RT-08 không làm cước chuyến FO-82 tự động đổi từ 25 kg thành 20 kg trong dữ kiện đã cho.

### Phần D — Phân loại bằng chứng

Với mỗi nhận định, đánh dấu một trong ba loại:

- **Tài liệu:** mới xác nhận khả năng hoặc nguyên lý trong tài liệu đúng sản phẩm.
- **Cấu hình:** đã xem điều kiện và thiết lập trong sandbox, chưa chạy trọn luồng.
- **Chứng từ:** đã thực hiện thử và có mã, trạng thái, lượng, mốc thời gian liên kết.

Viết một kết luận ngắn nêu rõ điều gì đã chứng minh và điều gì vẫn còn mở. Không dùng “tích hợp đạt” cho cả luồng nếu mới kiểm tra một điểm chuyển.

## 11. Tự đối chiếu sau khi hoàn thành

### 11.1. Số lượng và tải trọng

Ca chính xuất tổng:

```text
50 + 25 = 75 chiếc
50 × 1 = 50 kg cho FO-81
25 × 1 = 25 kg cho FO-82
```

Từng chuyến nằm trong giới hạn 50 kg. Không thể chở cả 75 kg trên một xe 50 kg trong một chuyến. Cũng không được cộng tải hai chuyến rồi kết luận mỗi xe bị quá tải.

Sau trả 5 chiếc:

| Vị trí và kiện | Số lượng còn |
|---|---:|
| A01 — HU-81 | 10 |
| A02 — HU-82 | 15 |
| A02 — HU-RT08 | 5 |
| Tổng lô L8 | 30 |

Phép kiểm tổng:

```text
100 nhập − 75 xuất + 5 trả = 30 chiếc tồn
```

HU-RT08 cần giữ tham chiếu trả hàng và lịch sử riêng. Cùng lô không có nghĩa được xóa dấu vết của lần trả.

Nhánh tải độc lập có 30 + 25 = 55 kg, vượt 5 kg. Đó không phải số lượng phát sinh thêm của SO-08.

### 11.2. Ba chỉ tiêu thời gian khác nhau

Quy ước chênh lệch giao nhận:

```text
Giờ khách nhận thực tế − giờ hẹn đã được duyệt gần nhất
```

| Chỉ tiêu | Cách tính | Kết quả |
|---|---|---|
| FO-81 so lịch đã duyệt | 10/06 09:50 − 10/06 10:00 | −10 phút: sớm 10 phút |
| FO-82 so lịch đã duyệt | 11/06 11:20 − 11/06 11:00 | +20 phút: trễ 20 phút |
| FO-82 so lịch gốc | 11/06 11:20 − 10/06 11:00 | +24 giờ 20 phút |
| Độ trễ thông tin DL-82 | 12/06 07:30 − 11/06 08:30 | 23 giờ |

Báo cáo theo lịch gốc dùng để xem mức thay đổi cam kết ban đầu. Báo cáo theo lịch được duyệt gần nhất dùng để đánh giá giao nhận theo quy ước của ca thử. Hai số có thể cùng tồn tại nếu ghi nhãn rõ.

Không dùng giờ ERP nhận phiếu xuất để kết luận khách nhận hàng muộn 23 giờ. Đây là hai sự kiện khác nhau.

### 11.3. Cước giao khách và cước mua

| Chuyến | Cước cố định | Cước theo kg | Trước phụ phí | Phụ phí đúng | Tổng |
|---|---:|---:|---:|---:|---:|
| FO-81 | 200.000 | 50 × 8.000 = 400.000 | 600.000 | 50.000 | 650.000 |
| FO-82 | 200.000 | 25 × 8.000 = 200.000 | 400.000 | 50.000 | 450.000 |
| Tổng | 400.000 | 600.000 | 1.000.000 | 100.000 | 1.100.000 |

Yêu cầu 1.150.000 cao hơn số chấp nhận 50.000 đồng do lặp một phụ phí. Không có cơ sở cộng khoản này vào giá nhập.

Cước mua IN-08 của VC-01 là 1.000.000 đồng cho 100 chiếc, tương ứng 10.000 đồng/chiếc. Nó phân bổ cho toàn lô theo giả định đề bài, khác khoản 1.100.000 đồng giao khách của VC-02.

Sau trả hàng, lượng bán thuần là 70 chiếc, nhưng FO-82 đã thực giao 25 kg. Không có điều khoản cho việc hoàn cước hay một chuyến trả hàng riêng trong dữ kiện. Vì vậy không tự giảm cước đi bằng cách thay tải FO-82 thành 20 kg.

### 11.4. Những kết luận được phép ghi

Ví dụ khi chỉ làm trên giấy:

> Đã lập phạm vi thử theo delivery, đối chiếu 75 chiếc trên hai chuyến, tải 50/25 kg, cước 1.100.000 đồng và ba chỉ tiêu thời gian riêng. Chưa có bằng chứng hệ thống vì chưa chạy sandbox.

Ví dụ khi có một phần chứng từ:

> Đã xác minh DL-81 tạo nhu cầu và liên kết tới chuyến trong sandbox, có đối chiếu 50 chiếc/50 kg. Chưa nghiệm thu DL-82, gửi lại xác nhận kho và xử lý thông tin đến muộn.

Không dùng kết luận “ASR hoạt động” chỉ vì tài liệu nói phiên bản đó hỗ trợ ASR.

## 12. Chẩn đoán sai lệch theo điểm đứt của luồng

| Hiện tượng | Cần kiểm tra trước | Không nên làm |
|---|---|---|
| Có SO nhưng không thấy nhu cầu vận tải | Phạm vi theo đơn hay delivery, điều kiện liên quan và trạng thái nguồn | Tạo thêm SO giống hệt |
| Delivery xuất hiện hai lần trong nhu cầu hiệu lực | Luồng theo đơn/delivery và quan hệ kế thừa | Xóa một bản tùy ý, mất dấu vết |
| Kho có đúng 25 chiếc, TM hiển thị 25 kg khác kỳ vọng | Đơn vị đo và quy đổi trọng lượng | Nới tải xe để bỏ cảnh báo |
| Đã có FO nhưng kho không nhận được thông tin | Mô hình tích hợp, tham chiếu, lỗi xử lý tại điểm nhận | Khẳng định mạng lỗi khi chưa có bằng chứng |
| Không thấy EWM TU trong ASR đã chọn | Kiểm tra mô hình ASR của release thực tế | Tạo TU chỉ vì bài mẫu cũ có TU |
| DL-82 tới ERP ngày 12/06 | Ngày thực tế, giờ nhận tin và khóa đối chiếu | Tạo một chuyến xuất mới ngày 12/06 |
| Phụ phí tổng cộng thành 150.000 | Thành phần phí theo từng chuyến và bản yêu cầu VC-02 | Ghi toàn bộ 1.150.000 vào chi phí |
| RT-08 gửi lại làm tồn tăng 10 | Định danh gốc, lịch sử xử lý và chứng từ nhận | Đăng một lần xuất bù không có nghiệp vụ thật |

Mỗi lỗi cần có người sở hữu, bằng chứng trước/sau và điều kiện đóng. Không được đóng lỗi tích hợp chỉ vì một người sửa tay số cuối kỳ cho bằng nhau.

## 13. Danh sách kiểm tra trước khi nghiệm thu phạm vi

- [ ] Ghi đúng sản phẩm, edition, release và hệ thống thử.
- [ ] Có quyết định nguồn nhu cầu theo đơn hay delivery.
- [ ] Có quyết định mô hình EWM TU hay ASR, không trộn hai mô hình.
- [ ] Truy được mã nguồn, dòng nguồn và đối tượng kế tiếp.
- [ ] Đơn vị chiếc và kg không bị hiểu lẫn.
- [ ] Kế hoạch hai chuyến không vượt tải.
- [ ] Thay đổi lịch có lịch sử và phê duyệt.
- [ ] Thời điểm xảy ra khác thời điểm nhận thông tin.
- [ ] Tác vụ gửi lại không tăng lượng, chuyến hay cước.
- [ ] Kho giữ đúng 30 chiếc, có dấu vết HU hàng trả.
- [ ] Cước giao khách tách khỏi cước mua.
- [ ] Kết luận phân biệt tài liệu, cấu hình và chạy chứng từ.
- [ ] Các nhánh thử được khôi phục, không làm thay đổi ca chính.

## 14. Tài liệu chính thức để tra cứu theo môi trường

Các nguồn sau dùng để xác nhận khái niệm và phạm vi sản phẩm. Khi thực hiện dự án, chọn đúng phiên bản trong SAP Help Portal và lưu lại phiên bản đã dùng.

- [SAP Help: Transportation Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/3dbac2009df0459da845e03e6802817f.html?locale=en-US).
- [SAP Help: Delivery- and Order-Based Planning, Outbound](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9e4c7843349e4fec94eace1636f70f10.html).
- [SAP Help: Integration with Extended Warehouse Management](https://help.sap.com/docs/sap_s4hana_on-premise/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/bd1fbe54f20dc40ae10000000a441470.html).
- [SAP Help: Advanced Shipping and Receiving for Embedded EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/c34f79e13e0c4de7ae72d8741cb25384.html?locale=en-us).
- [SAP Learning: Planning the Shipping and Receiving of Products](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/planning-the-shipping-and-receiving-of-products).

SAP Learning phân biệt chức năng tổ chức giao nhận trong EWM với công cụ lập kế hoạch vận tải và giải thích sự khác nhau khi tích hợp theo mô hình truyền thống hoặc ASR. Dùng nguồn này để hiểu vai trò kho, không thay tài liệu cấu hình đúng release. [SAP Learning: Planning the Shipping and Receiving of Products](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/planning-the-shipping-and-receiving-of-products)

**Điểm cần nhớ:** chọn phạm vi TM bằng yêu cầu vận tải và bằng chứng cần nghiệm thu. Tích hợp đúng không chỉ là “đã truyền thông điệp”, mà là cùng một nghiệp vụ được phản ánh nhất quán về chứng từ, lượng hàng, thời gian và chi phí, không mất dấu vết và không nhân đôi.
