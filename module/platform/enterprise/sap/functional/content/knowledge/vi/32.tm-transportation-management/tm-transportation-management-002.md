# Phân biệt nhu cầu vận tải, freight unit, freight order và freight booking

## Mục tiêu và phạm vi

Một đơn bán có thể sinh nhu cầu vận tải trước khi có giao hàng. Nhu cầu đó được chia thành những phần có thể lập kế hoạch, rồi được bố trí lên các chứng từ vận chuyển. Nếu nhầm các lớp này, người kiểm thử rất dễ đếm cùng một lượng hàng hai lần hoặc cho rằng có lệnh vận tải nghĩa là khách đã nhận hàng.

Sau bài học, bạn cần làm được bốn việc:

- Phân biệt câu hỏi nghiệp vụ mà từng đối tượng giải quyết.
- Truy từ chứng từ nguồn đến phần hàng cần vận chuyển và kế hoạch thực hiện.
- Giải thích vì sao số đơn, số giao hàng, số freight unit và số chuyến không nhất thiết bằng nhau.
- Đối chiếu ca TM-08 mà không tự tạo thêm chuyến, nhu cầu hoặc booking ngoài dữ kiện.

Bài thuộc SAP Functional: trọng tâm là cấu hình và kiểm chứng quy trình, dữ liệu chủ, chứng từ cùng các quan hệ liên phân hệ. Đây không phải hướng dẫn gọi API hay thao tác trên SAP sản xuất.

**Giới hạn triển khai:** thuật ngữ, ứng dụng và cách hiển thị liên kết phụ thuộc phiên bản SAP TM, mô hình triển khai và phạm vi tích hợp đã kích hoạt. OTR/DTR dưới đây giúp hiểu mô hình tích hợp đơn và giao hàng; không khẳng định mọi màn hình của mọi hệ SAP đều hiện hai chứng từ độc lập với cùng tên. Khi thực hành, ghi rõ hệ thử, phiên bản và mô hình tích hợp trước khi kết luận.

## 1. Bốn câu hỏi, bốn lớp đối tượng

| Lớp | Câu hỏi chính | Điều không thể suy ra chỉ từ lớp này |
|---|---|---|
| Nhu cầu vận tải | Cần chuyển hàng gì, bao nhiêu, từ đâu đến đâu, theo điều kiện nào? | Chưa chắc đã chọn xe, hãng vận tải hoặc chuyến thực hiện. |
| Freight unit, viết tắt FU | Phần nhu cầu nào được đưa vào lập kế hoạch như một đơn vị vận chuyển? | Không phải mặc nhiên một kiện vật lý hoặc một xe. |
| Freight order, viết tắt FO | Tổ chức và thực hiện vận chuyển trên chứng từ vận tải nào, với tuyến, nguồn lực và nhà vận tải liên quan? | Có FO chưa chứng minh xuất kho, giao đủ hoặc đã trả cước. |
| Freight booking, viết tắt FB | Đặt và quản lý vận chuyển theo mô hình booking nào, điển hình đường biển hoặc đường hàng không? | Không phải bước bắt buộc tiếp theo của mọi FO đường bộ. |

Bảng này là khung phân tích nghiệp vụ. Khi xác minh một bản ghi thực tế, luôn mở quan hệ chứng từ và loại chứng từ thay vì đoán từ tiền tố mã.

### 1.1. Nhu cầu không phải chuyến xe

Một yêu cầu “đưa 75 chiếc HH-08 từ K01 đến KH-08” mô tả hàng cần chuyển. Nó không tự trả lời:

- Có thể chở một lần hay phải chia lần?
- Đã xác nhận ngày giao nào?
- Xe nào, nhà vận tải nào có thể nhận?
- Phần nào còn mở sau khi giao lần đầu?

Hai hệ thống có thể trao đổi cùng một nhu cầu qua nhiều thông điệp. Số thông điệp không phải số lần phát sinh nhu cầu độc lập.

Trong mô hình tích hợp SAP ERP với TM, **order-based transportation requirement**, viết tắt OTR, phản ánh nhu cầu từ đơn. Khi giao hàng được tạo, **delivery-based transportation requirement**, viết tắt DTR, phản ánh nhu cầu từ giao hàng. Tài liệu SAP mô tả quan hệ DTR tiêu thụ nhu cầu OTR liên quan, thay vì cộng thêm một nhu cầu vận chuyển không liên hệ với đơn. Tham khảo [Order-Based Transportation Requirement](https://help.sap.com/docs/PRODUCT_ID/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/ea229f34c04a4fbb9b5557c190f8b35d.html) và [Consumption of Order-Based Transportation Requirements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/fc5544db448c48719a359b92101b24fe.html).

**Quy tắc kiểm thử:** khi cả nguồn đơn và nguồn giao hàng tồn tại, kiểm tra phần được thay thế/tiêu thụ và phần còn mở trước khi cộng số lượng trên báo cáo.

### 1.2. Freight unit không phải “một chiếc hàng”

FU là đơn vị hàng dùng cho lập kế hoạch vận tải; cách tạo phụ thuộc quy tắc xây dựng FU và dữ liệu nguồn. “Nhỏ nhất” trong khái niệm này không có nghĩa mỗi sản phẩm nhỏ nhất phải thành một FU. Một FU có thể bao gồm nhiều chiếc cần được vận chuyển cùng nhau. Xem [Freight Unit](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/84ae04461f244220a2d4ad17d548ae4b.html).

Với 75 chiếc, chưa thể kết luận có 75 FU. Cũng không thể kết luận có đúng hai FU chỉ vì cuối cùng giao hai lần. Muốn biết số FU thực tế, phải xem quy tắc xây dựng FU, kết quả sinh và lịch sử thay đổi.

Một thiết kế thử có thể chọn chia theo ngày giao; thiết kế khác có thể dùng tiêu chí lượng, trọng lượng hoặc sự tương thích. Các lựa chọn đó cần được cấu hình và ghi lại, không phải quy tắc mặc định áp dụng cho mọi hệ thống. Tài liệu [Creation and Editing of Freight Units](https://help.sap.com/docs/SAP_TRANSPORTATION_MANAGEMENT/54cf405c9d9e4c96bf091967ea29d6a7/2e86e6dc652b4f4aa4ac39c2d88595ca.html) là điểm bắt đầu để đối chiếu cơ chế tạo FU.

Phân biệt thêm:

- **HU, handling unit:** kiện/đơn vị đóng gói vật lý được nhận diện trong kho.
- **FU:** đơn vị nhu cầu phục vụ lập kế hoạch vận tải.
- **Dòng sản phẩm:** hàng hóa và lượng trên chứng từ nguồn.
- **Xe hoặc tài nguyên:** năng lực vận chuyển được bố trí.

Chúng có thể liên hệ nhưng không được đồng nhất chỉ vì cùng chứa mã HH-08.

### 1.3. Freight order không phải đơn bán

FO nằm ở phía tổ chức và thực hiện vận tải. Trong một ca đường bộ, người kiểm thử quan tâm tuyến/điểm dừng, phần hàng được gán, tải và nhà vận tải. Việc chọn nhà vận tải, giao thầu hoặc đấu thầu thuộc các khả năng xử lý của quản lý FO, không phải bằng chứng hàng đã giao thành công. Tham khảo [Freight Order Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/ff8bbbea9bd0421b9f833793d8d52b3d.html?locale=en-US&state=PRODUCTION&version=2025.002).

Ví dụ độc lập về ý nghĩa trạng thái: một FO đã lập và một FO đã được nhà vận tải chấp nhận đều có thể chưa xuất kho. Muốn chứng minh giao hàng, cần bằng chứng thực hiện liên quan, không chỉ ảnh danh sách FO.

Đối với bài này, đọc trạng thái thực tế theo nhãn và ngữ nghĩa của hệ thử. Không coi các từ “đã lập”, “đã phân công”, “đã xuất”, “đã nhận” là một trạng thái duy nhất.

### 1.4. Freight booking không phải “FO ở dạng nháp”

FB thường dùng trong vận tải biển và hàng không; nó có thể là chứng từ quản lý cả việc đặt vận chuyển và quá trình thực hiện tương ứng. Không định nghĩa FB đơn thuần là một chỗ giữ tạm rồi bắt buộc đổi thành FO. SAP có mô hình FO cho chặng lấy/giao nối với FB của chặng biển hoặc hàng không. Tham khảo [Freight Booking](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/bb8ae3ba0b00454fa1b797aeda9a4917.html?locale=en-US&state=PRODUCTION&version=2025.002) và [Pick-up and Delivery Freight Orders](https://help.sap.com/docs/PRODUCT_ID/54cf405c9d9e4c96bf091967ea29d6a7/06256f55b63e4e3aba39374122e2a0de.html).

Ví dụ khái niệm, không thuộc ca TM-08: một lô đi xe tới cảng, đi tàu rồi đi xe tới người nhận có thể cần các chứng từ phù hợp cho từng chặng. Để biết quan hệ thật, kiểm tra stage và document flow; không lấy số FB làm tổng số xe đường bộ.

## 2. Mô hình liên hệ: không phải dây chuyền bốn bước cứng

Sơ đồ sau mô tả vai trò. Nó không quy định thứ tự bắt buộc trên mọi phiên bản:

```text
Đơn / giao hàng và các ràng buộc nghiệp vụ
                    |
             Nhu cầu vận tải
                    |
        Xây dựng các freight unit
                    |
        Lập kế hoạch theo chặng
              /               \
    Freight order       Freight booking
    ví dụ đường bộ      ví dụ biển / hàng không
              \               /
           Bằng chứng thực hiện
                    |
        Đối chiếu lượng, thời gian, cước
```

Không đọc sơ đồ thành:

```text
Nhu cầu -> FU -> FO -> FB -> bắt buộc hoàn thành
```

Sai lầm của cách đọc đó là biến FO và FB thành hai bước nối tiếp cố định. Trong khi phân tích đúng phải hỏi **chặng nào, phương thức nào và loại chứng từ nào**.

### 2.1. Một FU và nhiều chặng

Khi cùng phần hàng đi qua nhiều chặng, nó xuất hiện trong quan hệ lập kế hoạch của các chặng. Không cộng lượng của các chặng thành lượng hàng mới.

Ví dụ thuần minh họa: cùng 10 chiếc được chở qua hai chặng vẫn là 10 chiếc hàng, dù có hai lượt vận chuyển theo chặng. Báo cáo khối lượng luân chuyển và báo cáo số lượng sản phẩm cần phân biệt phạm vi.

SAP mô tả việc quản lý chặng và cửa sổ thời gian trên FU; tham khảo [Transportation Stages and Dates/Times in the Freight Unit](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9c8fdae3f57b48bc9cf4d5cfae3f130c.html).

### 2.2. Một FO và nhiều nguồn hàng

Một chuyến được bố trí cho các phần nhu cầu tương thích không làm chúng mất nguồn gốc. Nếu có hai đơn khác nhau, người kiểm thử vẫn phải truy được lượng của từng đơn, từng điểm giao và yêu cầu riêng.

Ngược lại, một đơn có thể được giao nhiều lần. Chỉ dùng số đơn để ước tính số chuyến sẽ bỏ sót tải, lịch hẹn và giao từng phần.

Không kết luận quan hệ nhiều-một hoặc một-nhiều đã xảy ra trong hệ thử nếu chưa có dữ liệu. Đây là khả năng cần kiểm tra, không phải kết quả mặc định.

## 3. Ca thực hành TM-08: dữ liệu đủ dùng

Dùng dữ liệu giả lập của công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Đơn vị tiền là VND. Thuế, chiết khấu và chênh lệch tỷ giá trong ca chính bằng 0. Không gọi nhà vận tải hoặc thao tác SAP thật.

### 3.1. Hàng và chứng từ nguồn

| Mốc | Dữ kiện |
|---|---|
| Trước bán | Đã nhận 100 chiếc HH-08, cùng lô L8: 60 trong HU-81 tại A01 và 40 trong HU-82 tại A02. |
| 09/06 | SO-08 bán 75 chiếc cho KH-08, giá 160.000 đồng/chiếc. |
| 10/06 | DL-81 giao 50 chiếc từ A01; FO-81 thực hiện chuyến này. |
| 11/06 | DL-82 giao 25 chiếc từ A02; FO-82 thực hiện chuyến này sau khi khách duyệt dời lịch nhận một ngày. |
| 12/06, 07:30 | ERP mới nhận phiếu xuất DL-82; ngày xuất thực vẫn là 11/06. |
| 12/06, 08:00 | AR-08 lập một hóa đơn 12.000.000 đồng cho cả hai lần giao. |
| 12/06, 10:00 | RT-08 nhận lại 5 chiếc từ DL-82 vào HU-RT08 tại A02; CM-08 giảm phải thu 800.000 đồng. |

Mỗi chiếc nặng 1 kg; xe chở tối đa 50 kg. Khi xác nhận DL-82, máy quét gửi lại cùng tác vụ lấy 25 chiếc. RT-08 cũng có thể được gửi lại với nguyên mã. Hai lần gửi lại đều không được tạo thêm nghiệp vụ độc lập.

Ca chính không cung cấp số FU, mã FU hoặc FB. Các mã FO-81, FO-82 là định danh bài tập, không phải bằng chứng về dải số chứng từ chuẩn của SAP.

### 3.2. Lịch hẹn và sự kiện

| Chuyến | Xuất kho thực tế | Hẹn đầu | Hẹn được duyệt gần nhất | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt lịch mới của FO-82 lúc 09:00 ngày 10/06. Giờ ERP nhận phiếu xuất không phải giờ khách nhận hàng.

### 3.3. Cước chỉ dùng để đối chiếu chuyến

Mỗi chuyến có giá:

```text
200.000 + 8.000 × kg thực giao + 50.000 phụ phí một lần
```

VC-02 đòi 1.150.000 đồng vì lặp một phụ phí. Chỉ chấp nhận 1.100.000 sau điều chỉnh, hạch toán riêng vào chi phí bán hàng và chưa chi.

Bài này chỉ dùng số liệu đó để nhận biết hai chuyến thực tế và chống trùng. Không suy rằng lập FO tự tạo bút toán phải trả hay tự thanh toán.

## 4. Cách kiểm chứng trên bản sao thử

### Bước 1: Chốt mô hình và bằng chứng đầu vào

Ghi phiên bản, mô hình tích hợp và loại chứng từ đang dùng. Lưu bằng chứng nguồn SO-08, DL-81, DL-82 cùng ngày giờ nghiệp vụ.

Nếu hệ dùng OTR/DTR, kiểm tra liên kết tiêu thụ nhu cầu. Nếu mô hình khác biểu diễn quan hệ ngay trên đối tượng nguồn tích hợp, ghi đúng cách hệ đó thể hiện. Không tạo thêm OTR/DTR thủ công chỉ để giống sơ đồ học.

### Bước 2: Tách nhu cầu khỏi FU thực tế

Trên hệ thử, ghi danh sách FU thực tế có liên hệ SO-08 hoặc các giao hàng:

| Trường cần ghi | Mục đích |
|---|---|
| Mã và loại FU | Không nhận diện FU bằng tên kiện kho. |
| Chứng từ nguồn/dòng nguồn | Chứng minh phần nhu cầu từ đâu. |
| Lượng và đơn vị | Tránh nhầm chiếc với kg. |
| Điểm đi, điểm đến | Không gộp nhầm tuyến. |
| Chặng và thời gian | Hiểu phần nào đang được lập kế hoạch. |
| Quan hệ FO/FB | Biết nhu cầu đã được bố trí ở đâu. |
| Phần còn mở hoặc chưa được phân công | Không che phần hàng chưa có phương án. |

Không điền “2 FU” chỉ để khớp hai FO. Nếu chỉ đọc đề và không có hệ thử, ghi **chưa xác định từ dữ kiện**, không ghi **0 FU**.

### Bước 3: Kiểm tra kế hoạch FO của ca chính

Đối chiếu:

- FO-81 liên hệ DL-81, 50 chiếc tương ứng 50 kg.
- FO-82 liên hệ DL-82, 25 chiếc tương ứng 25 kg.
- Mỗi chuyến riêng không vượt 50 kg.
- Lịch FO-82 phản ánh lịch khách đã duyệt, vẫn giữ bằng chứng lịch gốc.
- Cập nhật muộn DL-82 phải khớp chuyến hiện có bằng khóa tham chiếu đã thống nhất, không sinh chuyến thứ ba.

Không dùng tên trường hoặc nút bấm giả định. Tìm thông tin tương đương trong ứng dụng được hỗ trợ của hệ thử và ghi lại bằng chứng thực tế.

### Bước 4: Phân biệt hoàn thành vận tải và cập nhật kế toán

So các mốc thực hiện vận chuyển với chứng từ kho, billing và công nợ liên quan. Một hóa đơn AR-08 phục vụ hai lần giao không biến hai FO thành một FO.

Khi RT-08 trả 5 chiếc, giữ lịch sử 75 chiếc đã vận chuyển ra. Nhận lại hàng là nghiệp vụ riêng. Nếu cần vận chuyển chiều về, phải có yêu cầu và bằng chứng phù hợp; đề không cung cấp nên không tự tạo thêm FO hay FB.

### Bước 5: Phân loại phần không có dữ liệu

Dùng ba nhãn khác nhau:

- **Không phát sinh theo phạm vi đề:** ví dụ đề ca chính không có chặng biển/hàng không hoặc FB được cung cấp.
- **Chưa xác định:** ví dụ số FU thực tế khi chưa xem cấu hình và kết quả tạo FU.
- **Không đạt:** chỉ dùng khi có điều kiện mong đợi và bằng chứng hệ thử vi phạm.

Không dùng “không thấy FB” làm lỗi mặc định của ca đường bộ.

## 5. Bài tập tự làm

Đọc dữ kiện ở mục 3, chưa xem phần đối chiếu ở mục 6.

### Bài A: Phân loại đối tượng

1. SO-08, DL-81, HU-81 và FO-81 thuộc những lớp nào?
2. Có thể đồng nhất HU-81 với một FU không? Nêu bằng chứng còn thiếu.
3. Có thể khẳng định SO-08 tạo đúng hai FU không?
4. Có bắt buộc lập FB sau FO-81 để hoàn tất chuyến đường bộ không?

### Bài B: Lượng, tải và số chứng từ

1. Lập bảng lượng đã giao ra theo hai FO.
2. Tính tải sử dụng của từng chuyến so với giới hạn 50 kg.
3. Giải thích vì sao hai chuyến không thể bị gộp thành một chuyến 75 kg trên chiếc xe mẫu.
4. Sau trả 5 chiếc, phân biệt lượng giao ra lịch sử, lượng bán thuần và tồn kho cuối.

### Bài C: Thông điệp muộn và trùng

1. DL-82 tới ERP ngày 12/06 có phải bằng chứng một chuyến mới trong ngày đó không?
2. Cần giữ những khóa liên hệ nào để tránh sinh thêm nhu cầu/chuyến?
3. Thông điệp lấy hàng 25 chiếc gửi lại sẽ làm sai những số nào nếu ghi nhận trùng?
4. Vì sao RT-08 gửi lại không được giảm nhu cầu bán thêm 5 chiếc lần nữa?

### Bài D: Hai nhánh độc lập

Đặt lại dữ liệu sau mỗi nhánh; không cộng vào ca chính.

- **Nhánh tải:** hai đơn độc lập cùng tuyến có tải 30 và 25 kg. Chỉ có phương án xe 50 kg. Đánh giá việc gán cả hai lên cùng một chuyến. Nếu nhà vận tải từ chối chuyến thứ hai, xử lý trạng thái 25 kg thế nào?
- **Nhánh giảm giao:** đã lấy 25 chiếc nhưng khách giảm xuống 20 trước xuất. Đề yêu cầu trả 5 về A02. Nêu các điểm cần kiểm tra ở nguồn nhu cầu, phần hàng lập kế hoạch, tải FO và kho. Không coi việc sửa FO là thay cho chứng từ kho.

## 6. Tự đối chiếu

### 6.1. Đáp án phân loại

- SO-08 là đơn bán nguồn; nó không phải FO chỉ vì cả hai đều được gọi là “order”.
- DL-81 là chứng từ giao hàng nguồn cho phần 50 chiếc.
- HU-81 là kiện kho; không đủ bằng chứng để nói nó chính là một FU.
- FO-81 là định danh chuyến/lệnh vận tải trong bài tập.
- Số FU là chưa xác định từ dữ kiện. Cần quy tắc tạo và danh sách FU thực tế.
- Không có yêu cầu FB trong ca đường bộ này; FO không bắt buộc chuyển thành FB.

### 6.2. Đáp án lượng và tải

| Chỉ tiêu | Phép tính | Kết quả |
|---|---|---:|
| Lượng vận chuyển ra lịch sử | 50 + 25 | 75 chiếc |
| Tải FO-81 | 50 × 1 | 50 kg |
| Tải FO-82 | 25 × 1 | 25 kg |
| Sử dụng tải FO-81 | 50 / 50 | 100% |
| Sử dụng tải FO-82 | 25 / 50 | 50% |
| Tải nếu gộp toàn bộ trên một chuyến | 75 × 1 | 75 kg, vượt 25 kg |
| Lượng bán thuần sau RT-08 | 75 − 5 | 70 chiếc |
| Tồn cuối ca chính | 100 − 75 + 5 | 30 chiếc |

Tổng 75 kg qua hai chuyến không vi phạm giới hạn 50 kg mỗi chuyến. Giới hạn tải áp dụng cho phương án vận chuyển cụ thể, không phải tổng hàng của cả kỳ.

Sau RT-08, A01 còn 10 chiếc trong HU-81. A02 còn 15 chiếc trong HU-82 và 5 chiếc trong HU-RT08. Ba kiện chứa tổng 30 chiếc lô L8. Không lấy ba HU cuối kỳ làm số FU hoặc số FO.

Việc bán thuần còn 70 chiếc không xóa bằng chứng hai chuyến đã chở 75 chiếc đi. Nếu báo cáo dùng hai khái niệm này thay nhau, phải sửa định nghĩa báo cáo.

### 6.3. Đáp án thời gian và thông điệp

FO-82 xuất ngày 11/06 lúc 08:30; ERP nhận phiếu lúc 07:30 ngày 12/06, chậm 23 giờ. Đây là độ trễ cập nhật chứng từ kho, không phải thời gian xe chở hàng.

Theo hẹn được duyệt gần nhất, FO-81 sớm 10 phút, FO-82 trễ 20 phút. Nếu so FO-82 với hẹn gốc thì trễ 24 giờ 20 phút. Hai cách so cần nhãn khác nhau.

Một bản tin DL-82 tới muộn vẫn phải liên hệ đúng DL-82 và FO-82. Khóa nghiệp vụ cần thể hiện hệ nguồn, loại chứng từ, mã và dòng chứng từ cùng định danh sự kiện/tác vụ được tích hợp. Cách triển khai khóa cụ thể do thiết kế tích hợp quyết định.

Bản tin lặp không được làm tăng lượng giao, tải chuyến, số nhu cầu hoặc số chuyến. Cũng không được tự hủy một nghiệp vụ hợp lệ chỉ để “cân” số trùng. Cần giữ lịch sử nhận thông điệp và kết quả xử lý có thể truy vết.

### 6.4. Đáp án cước

```text
FO-81: 200.000 + 8.000 × 50 = 600.000 trước phụ phí
        600.000 + 50.000 = 650.000

FO-82: 200.000 + 8.000 × 25 = 400.000 trước phụ phí
        400.000 + 50.000 = 450.000

Tổng chấp nhận: 650.000 + 450.000 = 1.100.000
Khoản đòi thừa: 1.150.000 − 1.100.000 = 50.000
```

Đây là cước giao cho khách, không phải cước mua 1.000.000 của VC-01. Không cộng vào giá nhập hàng. Chưa chi tiền cho VC-02 trong ca chính.

### 6.5. Đáp án nhánh độc lập

**Nhánh tải:** 30 + 25 = 55 kg, vượt giới hạn 50 kg. Phương án gán cả hai trên một chuyến như vậy không đạt điều kiện bài tập. Nếu nhà vận tải từ chối chuyến thứ hai, 25 kg vẫn phải được theo dõi chờ phân công và cập nhật dự kiến; không ghi thành đã giao hoặc làm mất nhu cầu. Không tự kết luận đã có nhà vận tải thay thế.

**Nhánh giảm giao:** nguồn chỉ còn yêu cầu giao 20; kiểm tra quan hệ thay đổi tới phần nhu cầu/FU được cấu hình và tải dự kiến phù hợp. Kho phải trả lại 5 chiếc về A02 theo đề. Nếu chưa xuất thì không được ghi xuất 25 rồi bù bằng một giao dịch trả hàng của khách không có thật. Việc điều chỉnh trên hệ phải đi theo trạng thái hiện tại và quyền được cấp.

## 7. Ma trận lỗi dễ gặp

| Nhận định sai | Hậu quả | Cách phát hiện |
|---|---|---|
| Có 75 chiếc nên phải có 75 FU | Thiết kế kiểm thử áp một quy tắc không tồn tại | So quy tắc tạo và danh sách FU thực tế. |
| Có hai giao hàng nên chắc chắn có hai FU | Bỏ qua chia/gộp và lịch sử lập kế hoạch | Truy quan hệ từng dòng nguồn. |
| HU là FU | Trộn dữ liệu kho và đơn vị lập kế hoạch | So loại đối tượng, khóa và mục đích nghiệp vụ. |
| FO tồn tại nghĩa là khách đã nhận | Kết luận hoàn thành quá sớm | Kiểm tra sự kiện nhận hàng và chứng từ thực hiện. |
| FO bắt buộc sinh FB | Tạo bước thừa trong ca đường bộ | Kiểm tra phương thức và mô hình chặng. |
| OTR và DTR đều phải cộng toàn bộ | Nhân đôi nhu cầu | Kiểm tra tiêu thụ và phần còn mở. |
| ERP nhận DL-82 ngày 12/06 nên có chuyến mới | Trùng chuyến, sai ngày vận chuyển | So ngày xuất thực và khóa liên kết FO-82. |
| RT-08 làm lịch sử giao ra chỉ còn 70 | Mất dấu 75 chiếc đã chở | Tách giao ra, nhận lại và bán thuần. |
| Có FO nên tự động ghi phải trả/chi tiền | Nhầm vận tải với kế toán và thanh toán | Truy riêng chứng từ cước và trạng thái thanh toán. |

## 8. Tiêu chí hoàn thành bài

Người học đạt mục tiêu khi trình bày được một bộ bằng chứng hoặc phân tích có các điểm sau:

- Bốn lớp đối tượng được định nghĩa bằng vai trò, không bằng cách dịch tên.
- Không biến FO và FB thành hai bước bắt buộc nối tiếp nhau.
- Quan hệ nguồn–nhu cầu–FU–chặng–FO/FB được truy rõ trong phạm vi hệ thử.
- Không bịa số FU hoặc FB khi đề chưa cung cấp.
- Ca TM-08 có đúng hai chuyến đã cho: 50 kg và 25 kg, không sinh chuyến thứ ba từ bản tin muộn.
- Lượng giao ra 75, trả lại 5, bán thuần 70 và tồn 30 được phân biệt.
- Cước được đối chiếu 1.100.000 đồng, phần lặp 50.000 bị loại.
- Mọi kết luận “đã chạy thử” có bằng chứng thực hiện; nếu chỉ phân tích đề hoặc tài liệu thì nói đúng như vậy.

**Tóm tắt:** nhu cầu nói việc cần chuyển, FU nói phần hàng để lập kế hoạch, FO/FB nói cách tổ chức vận tải theo mô hình phù hợp. Mỗi lớp có khóa, trạng thái và bằng chứng riêng; quan hệ giữa chúng quan trọng hơn việc cố làm cho số lượng chứng từ bằng nhau.
